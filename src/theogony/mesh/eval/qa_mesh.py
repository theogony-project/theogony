"""The answer arm on a corpus the model does not know by heart (PHX-1110).

PHX-1098 closed the founding corpus as a control group: deepseek answers Hesiod
at 86% with no context at all, so on that corpus the Constellation arm measures
the price of being bound to the material, not the value of the graph. The
question "does the graph help answering" can only be asked where the prior is
low. HippoRAG's 2WikiMultihopQA is such a corpus (closed-book 24.8% EM, PHX-1089).

What PHX-1089 measured there was *passages*: retrieval hands the model whole
paragraphs, and Spreading Activation over a cheap spaCy graph chose them. What
it did not measure is the substrate's own consumption format — the
Constellation of entities and typed relations that `mesh ask` renders — on a
corpus the model has not memorised. That is this module.

Two pieces:

- **Replay ingestion.** `scripts/mesh_qa_kadmos.py` already paid for a Kadmos
  reading of every 2Wiki passage and cached it. A provider that answers the
  paragraph prompt from that cache lets the shipped write path build a real
  mesh from 6,119 passages without a single LLM call — the same linker, the
  same identity resolution, the same edges a user's corpus would get.

- **Five arms, one scorer.** `closed_book` (the prior), `passages` (top-k
  passages by cosine — PHX-1089's kNN arm, the bridge to published numbers),
  `vector_only` (top-k mesh entities by cosine, as descriptions),
  `constellation` (the same kind of entities plus the relations among them, the
  shipped rendering) and `constellation_typed` (the same, without the
  structural descriptors that make up 60% of the shipped relation list).
  Scored with SQuAD EM/F1 against the answer key, because the founding scorer
  strips digits and half of 2Wiki's answers are dates.

The comparison that matters is `constellation` against `vector_only`: same
node store, same embedding, and the only difference is whether the edges are
shown. The comparison against `passages` says whether the graph's rendering is
competitive with plain RAG at all, which is a different and harsher question.
"""

from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import math
import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from theogony.agents.spend import RunMustStop
from theogony.mesh.eval.corpus_answers import _vector_context
from theogony.mesh.eval.qa_answers import (
    QAAnswerResult,
    _normalise,
    answered_by,
    best_over_golds,
    build_context,
    served_by,
)
from theogony.mesh.eval.qa_retrieval import QAPassage, QAQuestion
from theogony.mesh.ingestion.linker import NamingGuard
from theogony.mesh.ingestion.replay import (
    ReplayReadingProvider,
    ReplayReport,
    load_readings,
    reading_key,
    replay_text,
)
from theogony.mesh.retrieval.constellation import Constellation, render_constellation
from theogony.mesh.retrieval.defaults import DEFAULT_TOP_K
from theogony.mesh.retrieval.retrieve import RetrievalResult, retrieve
from theogony.mesh.runtime.contradiction import MENTION_CONTEXTS
from theogony.mesh.runtime.oneiros_tick import MeshRuntime

QA_ARMS = ("closed_book", "passages", "vector_only", "constellation", "constellation_typed")
# The two repairs PHX-1110 asked for, as arms beside the measured five (PHX-1113,
# PHX-1114): a prompt that lets a yes/no question be answered yes or no, and the
# source paragraphs of the seed-touching entities laid beside the typed
# Constellation. `_yn` suffixes the prompt variant onto an arm.
EXTRA_ARMS = ("constellation_typed_yn", "constellation_sources", "constellation_sources_yn")
# The passages arm on the sources arms' terms (PHX-1131): the yes/no sentence it
# was not given, and a passage budget that reads as much text as the sources arm
# does (`passages_long`, `long_passage_k` passages).
FAIRNESS_ARMS = ("passages_yn", "passages_long", "passages_long_yn")
# A prompt that lets the model answer from its own knowledge where the material
# does not hold the answer (PHX-1132): where the Constellation's material missed
# the answer it scored below the model with no material at all, 4 / 18 on 2Wiki
# and 18 / 42 on HotpotQA. `_prior` suffixes the variant onto an arm, after `_yn`.
PRIOR_ARMS = ("passages_prior", "constellation_typed_prior", "constellation_sources_yn_prior")
# The typed Constellation held to a length given per question (PHX-1134): with
# accrual its material was 76% longer on HotpotQA (PHX-1133), so what it reads
# and how much it reads were not told apart. The entity list is cut or extended
# in its ranking order until the material is nearest the target, which is the
# same question's material on another build (`length_targets`); a description
# is never cut, so what accrual wrote stays whole where it is shown.
MATCHED_ARMS = ("constellation_typed_matched",)
ALL_ARMS = QA_ARMS + EXTRA_ARMS + FAIRNESS_ARMS + PRIOR_ARMS + MATCHED_ARMS
DEFAULT_PASSAGE_K = 5
# How deep the matched arm retrieves when its target is longer than the
# material at `top_k`. On the HotpotQA mesh without accrual 200 entities render
# about 19,000 characters of material, against a longest target of 20,713; in
# PHX-1134's sitting no question fell more than 10% short.
DEFAULT_MATCHED_DEPTH = 200
# The comparisons a run is read by, (arm, baseline): what the edges add, what
# the rendering is worth against plain retrieval and against the prior, and the
# two repairs. Here and not in the script, so that a finished run is re-read
# through the same pairs it was written with (PHX-1127).
QA_PAIRS: tuple[tuple[str, str], ...] = (
    ("constellation", "vector_only"),
    ("constellation", "passages"),
    ("constellation", "closed_book"),
    ("constellation_typed", "constellation"),
    ("constellation_typed", "vector_only"),
    ("constellation_typed", "passages"),
    ("constellation_typed", "closed_book"),
    ("vector_only", "closed_book"),
    ("passages", "closed_book"),
    # PHX-1113 / PHX-1114
    ("constellation_typed_yn", "constellation_typed"),
    ("constellation_sources", "constellation_typed"),
    ("constellation_sources", "passages"),
    ("constellation_sources_yn", "constellation_typed"),
    ("constellation_sources_yn", "constellation_sources"),
    ("constellation_sources_yn", "passages"),
    # PHX-1131
    ("passages_yn", "passages"),
    ("passages_long", "passages"),
    ("constellation_sources_yn", "passages_yn"),
    ("constellation_sources", "passages_long"),
    ("constellation_sources_yn", "passages_long_yn"),
    # PHX-1132
    ("passages_prior", "passages"),
    ("constellation_typed_prior", "constellation_typed"),
    ("constellation_sources_yn_prior", "constellation_sources_yn"),
    ("constellation_sources_yn", "closed_book"),
    ("constellation_typed_prior", "closed_book"),
    ("constellation_sources_yn_prior", "closed_book"),
    # PHX-1134
    ("constellation_typed_matched", "constellation_typed"),
)

# ---------------------------------------------------------------------------
# Replay ingestion — the provider and the key live in `mesh.ingestion.replay`
# since PHX-1112 made the replay a shipped path; re-exported here because the
# scripts and tests of PHX-1110 import them from this module.
# ---------------------------------------------------------------------------


def paragraph_of(passage: QAPassage) -> str:
    """The paragraph Kadmos read: title and text on one line, as the cache was built.

    Stripped, because the reader strips each paragraph it splits out of the
    source text and the replay has to find it again under exactly that string.
    """
    return f"{passage.title}. {passage.text}".strip()


def readings_by_paragraph(
    passages: Sequence[QAPassage], readings: dict[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Re-key the cache by the paragraph string the reader will send."""
    return {
        paragraph_of(p): readings[reading_key(p.text)]
        for p in passages
        if reading_key(p.text) in readings
    }


# The name PHX-1110's scripts and tests know the report by.
ReplayIngestReport = ReplayReport


async def ingest_cached_readings(
    runtime: MeshRuntime,
    passages: Sequence[QAPassage],
    readings: dict[str, dict[str, Any]],
    *,
    source_identifier: str = "qa_bench",
    title: str = "QA benchmark corpus",
    max_paragraphs: int = 0,
    compact_every: int = 200,
    on_call: Callable[[int], None] | None = None,
    accrue_descriptions: bool = True,
    accrue_unnamed: bool = False,
    revise_identity_vector: bool = False,
    naming_guard: NamingGuard = "v2",
) -> ReplayIngestReport:
    """Write a corpus into a mesh through the shipped reader, readings replayed.

    One `read_text` call over the whole corpus, paragraphs separated by blank
    lines, so the corpus is one source anchor with one paragraph anchor per
    passage — the shape a book gets. The passages are joined the way the cache
    was keyed (`paragraph_of`), and none of the HippoRAG passages contains a
    blank line, so the reader's split recovers them exactly.
    """
    text = "\n\n".join(paragraph_of(p) for p in passages)
    # The replay keys by the paragraph string; the cache was keyed by the
    # passage text. Re-key once so `replay_text` finds every passage.
    by_text = {
        reading_key(paragraph_of(p)): readings[reading_key(p.text)]
        for p in passages
        if reading_key(p.text) in readings
    }
    result = await replay_text(
        runtime,
        text,
        by_text,
        source_type="qa_bench",
        source_identifier=source_identifier,
        title=title,
        anchor=source_identifier,
        max_paragraphs=max_paragraphs,
        compact_every=compact_every,
        on_call=on_call,
        accrue_descriptions=accrue_descriptions,
        accrue_unnamed=accrue_unnamed,
        revise_identity_vector=revise_identity_vector,
        naming_guard=naming_guard,
    )
    return ReplayIngestReport(
        paragraphs=len(passages) if not max_paragraphs else min(len(passages), max_paragraphs),
        hits=result.hits,
        misses=result.misses,
        report=result.report,
    )


# ---------------------------------------------------------------------------
# The four arms
# ---------------------------------------------------------------------------

# The wording is PHX-1089's, so the closed-book arm here and there are the same
# measurement; only "passages" becomes "material", since two of the arms hand
# the model entities rather than paragraphs.
_ASK = (
    "Reply with the shortest span that answers it — a name, a date, a phrase — "
    "and nothing else. No sentence, no explanation."
)
_SYSTEM_MATERIAL = f"Answer the question using ONLY the material given. {_ASK}"
_SYSTEM_CLOSED = f"Answer the question from your own knowledge. {_ASK}"
# PHX-1113: a list of entities tempted the model into an entity where the
# question asked whether something is the case — "Iran" for "are both villages
# in the same country?" — on 30 of 110 yes/no questions. One sentence names the
# question form and the two answers it takes; nothing else changes.
_YES_NO = (
    "If the question is a yes/no question — it begins with Are, Is, Do, Does, Did, "
    "Was, Were or Has — answer yes or no."
)
# PHX-1132: "ONLY the material" holds the model to the material where the
# material is silent, and there the Constellation scored below the prior. The
# variant drops "ONLY" and says what to do then; the rest of the prompt is the
# same.
_SYSTEM_MATERIAL_PRIOR = (
    "Answer the question using the material given; where the material does not hold "
    f"the answer, answer from your own knowledge. {_ASK}"
)


def system_prompt(arm: str) -> str:
    """The system prompt of an arm: closed book, or the material prompt with the
    `_yn` sentence (PHX-1113) and the `_prior` permission (PHX-1132) as named."""
    stem = arm.removesuffix("_prior")
    if stem == "closed_book":
        return _SYSTEM_CLOSED
    material = _SYSTEM_MATERIAL_PRIOR if arm.endswith("_prior") else _SYSTEM_MATERIAL
    return f"{material} {_YES_NO}" if stem.endswith("_yn") else material


def base_arm(arm: str) -> str:
    """The arm with its prompt variants taken off: what material it reads."""
    return arm.removesuffix("_prior").removesuffix("_yn")


def unit_rows(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    unit: np.ndarray = vectors / np.where(norms == 0.0, 1.0, norms)
    return unit


def nearest_passages(passage_vectors: np.ndarray, query: Sequence[float], k: int) -> list[int]:
    """Top-k passages by cosine; `passage_vectors` must be row-normalised."""
    q = np.asarray(query, dtype=np.float32)
    norm = float(np.linalg.norm(q))
    if norm > 0.0:
        q = q / norm
    scores = passage_vectors @ q
    k = max(0, min(k, len(scores)))
    if k == 0:
        return []
    top = np.argpartition(-scores, k - 1)[:k]
    return [int(i) for i in top[np.argsort(-scores[top])]]


def _contains_any(context: str, golds: Sequence[str]) -> bool:
    haystack = f" {_normalise(context)} "
    return any(f" {_normalise(g)} " in haystack for g in golds if g)


# ---------------------------------------------------------------------------
# The source paragraphs behind a Constellation (PHX-1114)
# ---------------------------------------------------------------------------

_PARAGRAPH_REF = re.compile(r"#p(\d+)$")


@dataclass
class SourceIndex:
    """From an entity to the passages whose paragraphs mention it.

    The mesh holds no paragraph text, only a reference on each chunk
    (`raw_text_ref`, ``<source>#p<N>`` with N counted from one, as the reader
    numbers paragraphs) and a witness edge from the chunk to every entity the
    reader found in it — the two creation contexts the substrate itself counts
    as a mention (`MENTION_CONTEXTS`). The benchmark holds the passage texts,
    so the two together put the paragraph an entity was read from back beside
    it.
    """

    entity_chunks: dict[str, list[str]]
    chunk_passage: dict[str, int]
    chunk_entities: dict[str, set[str]]

    @classmethod
    def from_runtime(cls, runtime: MeshRuntime) -> SourceIndex:
        chunk_passage: dict[str, int] = {}
        for chunk in runtime.nodes.iter_chunks(page_size=1024):
            match = _PARAGRAPH_REF.search(str(chunk.raw_text_ref or ""))
            if match:
                chunk_passage[str(chunk.id)] = int(match.group(1)) - 1
        entity_chunks: dict[str, list[str]] = {}
        chunk_entities: dict[str, set[str]] = {}
        # One scan of the edge table, once per run — 650k edges in about ten
        # seconds on the 2Wiki mesh; a per-question read would be the
        # one-transaction-per-item defect this substrate keeps having.
        for edge in runtime.edges.load_all_edges():
            if edge.creation_context not in MENTION_CONTEXTS:
                continue
            source, target = str(edge.source_id), str(edge.target_id)
            if source in chunk_passage:
                entity_chunks.setdefault(target, []).append(source)
                chunk_entities.setdefault(source, set()).add(target)
        if not entity_chunks:
            # Silently the sources arm would then be the typed arm under another name.
            raise ValueError(
                "SourceIndex is empty: no chunk with a '<source>#p<N>' raw_text_ref is "
                "reached by a mention edge; this mesh was not read by the shipped reader "
                "from a passage list"
            )
        return cls(
            entity_chunks=entity_chunks, chunk_passage=chunk_passage, chunk_entities=chunk_entities
        )

    def check_passages(self, passages: Sequence[QAPassage]) -> None:
        """The passage list must be the one the mesh was read from."""
        highest = max(self.chunk_passage.values())
        if highest >= len(passages):
            raise ValueError(
                f"the mesh refers to paragraph #{highest + 1} but the passage list holds "
                f"{len(passages)}; these are not the same corpus"
            )

    def passages_for(self, entity_ids: Sequence[str], *, limit: int) -> list[int]:
        """Up to ``limit`` passages for the entities, the ones that join them first.

        A paragraph that mentions several of the entities is where their
        relation was read from — the second hop of a comparison question, where
        PHX-1114's dates stand — so candidates are ranked by how many of the
        listed entities they mention, then by the position of the first entity
        that brought them, then in the order the reader appended them. Without
        the ranking a seed read from ``limit`` or more paragraphs fills the
        budget alone with its first paragraphs in corpus order, and no
        neighbour's paragraph is reached (found by review before this shipped).
        """
        listed = {e: pos for pos, e in enumerate(entity_ids)}
        first_seen: dict[str, tuple[int, int]] = {}
        order = 0
        for pos, entity_id in enumerate(entity_ids):
            for chunk_id in self.entity_chunks.get(entity_id, ()):
                if chunk_id not in first_seen:
                    first_seen[chunk_id] = (pos, order)
                    order += 1
        ranked = sorted(
            first_seen,
            key=lambda c: (
                -len(self.chunk_entities.get(c, set()) & listed.keys()),
                first_seen[c],
            ),
        )
        seen: set[int] = set()
        out: list[int] = []
        for chunk_id in ranked:
            index = self.chunk_passage.get(chunk_id)
            if index is None or index in seen:
                continue
            seen.add(index)
            out.append(index)
            if len(out) >= limit:
                break
        return out


def seed_touching_entities(constellation: Any) -> list[str]:
    """The seeds in the order retrieval ranked them, then the other endpoints
    of the edges that touch a seed, in the Constellation's edge order.

    Wider than the relations `render_constellation(typed_only=True)` shows:
    every seed-touching edge counts, structural descriptors included, so a
    neighbour reached only over `co_mentions_in_paragraph` or a source anchor
    can appear here. Ids without chunks contribute no passage.
    """
    seeds = list(constellation.seed_node_ids)
    seed_set = set(seeds)
    ordered = list(seeds)
    for edge in constellation.edges:
        if edge.source_id not in seed_set and edge.target_id not in seed_set:
            continue
        for node_id in (edge.source_id, edge.target_id):
            if node_id not in seed_set and node_id not in ordered:
                ordered.append(node_id)
    return ordered


def sources_text(
    constellation: Any,
    passages: Sequence[QAPassage],
    index: SourceIndex,
    passage_k: int,
) -> tuple[str, int]:
    """The typed Constellation, then the paragraphs its seed-touching entities
    were read from; returns the text and how many paragraphs it attached."""
    text = render_constellation(constellation, typed_only=True)
    hits = index.passages_for(seed_touching_entities(constellation), limit=passage_k)
    if hits:
        text += "\n\nSource passages:\n" + build_context(list(passages), hits, top_k=passage_k)
    return text, len(hits)


def constellation_prefix(constellation: Constellation, n: int) -> Constellation:
    """The Constellation with only its first `n` entities, in its own ranking
    order, the source anchors it carries, and the edges among what is kept.

    Edge order is the Constellation's; an edge is dropped only when an endpoint
    is. So the prefix of all entities is the Constellation itself, rendered byte
    for byte the same (PHX-1134).
    """
    content = [node.node_id for node in constellation.nodes if not node.is_source_anchor]
    kept = set(content[: max(0, n)]) | {
        node.node_id for node in constellation.nodes if node.is_source_anchor
    }
    return constellation.model_copy(
        update={
            "nodes": [node for node in constellation.nodes if node.node_id in kept],
            "edges": [
                e for e in constellation.edges if e.source_id in kept and e.target_id in kept
            ],
        }
    )


def fit_to_length(constellation: Constellation, target: int) -> tuple[str, int]:
    """The typed rendering of the entity prefix whose length is nearest `target`
    characters, and how many entities it shows; a tie goes to fewer entities.

    At least one entity is shown when the Constellation has one. Every prefix is
    rendered and compared rather than the scan stopped at the first one past the
    target: the relation list is capped at 120 lines, so a longer prefix is not
    guaranteed a longer rendering.
    """
    count = sum(1 for node in constellation.nodes if not node.is_source_anchor)
    best_text = render_constellation(constellation_prefix(constellation, 0), typed_only=True)
    best_n, best_gap = 0, abs(len(best_text) - target)
    for n in range(1, count + 1):
        text = render_constellation(constellation_prefix(constellation, n), typed_only=True)
        gap = abs(len(text) - target)
        if best_n == 0 or gap < best_gap:
            best_text, best_n, best_gap = text, n, gap
    return best_text, best_n


def prompt_sha256(system: str, prompt: str) -> str:
    """The hash of what a reader is handed: the system prompt and the prompt.

    Two runs whose rows carry the same hash asked the same thing, whatever
    model answered; a reader outside the project echoes it back with its
    answer, so the scorer can refuse an answer to another prompt (PHX-1150).
    """
    blob = json.dumps([system, prompt], ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


@dataclass
class QAJob:
    result: QAAnswerResult
    system: str
    prompt: str
    golds: list[str]


def build_qa_jobs(
    runtime: MeshRuntime,
    embed: Callable[[str], Sequence[float]],
    questions: Sequence[QAQuestion],
    passages: Sequence[QAPassage],
    passage_vectors: np.ndarray | None,
    *,
    arms: Sequence[str] = QA_ARMS,
    top_k: int = DEFAULT_TOP_K,
    passage_k: int = DEFAULT_PASSAGE_K,
    long_passage_k: int | None = None,
    source_index: SourceIndex | None = None,
    length_targets: Mapping[str, int] | None = None,
    matched_depth: int = DEFAULT_MATCHED_DEPTH,
    **retrieve_kwargs: Any,
) -> list[QAJob]:
    """Every (question, arm) prompt, contexts built once.

    `gold_in_context` is filled here, on the exact text the model will read, as
    a token-boundary match on the SQuAD-normalised strings — the ceiling each
    arm worked against, which is what separates a reading problem from a
    retrieval problem (PHX-1089).

    An arm ending in ``_yn`` is its base arm with the yes/no sentence appended
    to the system prompt and nothing else changed (PHX-1113); one ending in
    ``_prior`` lets the model answer from its own knowledge where the material
    is silent (PHX-1132). ``passages_long`` reads ``long_passage_k`` passages
    (PHX-1131). ``constellation_typed_matched`` is the typed Constellation with
    its entity list cut or extended to the length ``length_targets`` gives the
    question (question id -> characters of material), from the Constellation at
    ``top_k`` when the target is no longer than it and from one retrieved at
    ``matched_depth`` when it is (PHX-1134).
    """
    unknown = [a for a in arms if a not in ALL_ARMS]
    if unknown:
        raise ValueError(f"unknown arm(s) {unknown!r}; choose from {ALL_ARMS}")
    if any(base_arm(a) == "passages_long" for a in arms) and (
        long_passage_k is None or long_passage_k < 1
    ):
        raise ValueError(f"the passages_long arms need long_passage_k >= 1, not {long_passage_k}")
    if any(a.startswith("constellation_sources") for a in arms):
        if source_index is None:
            raise ValueError("the sources arms need a SourceIndex (SourceIndex.from_runtime)")
        source_index.check_passages(passages)
    if any(a in MATCHED_ARMS for a in arms):
        if length_targets is None:
            raise ValueError("the matched arm needs length_targets (question id -> characters)")
        missing = [q.qid for q in questions if q.qid not in length_targets]
        if missing:
            raise ValueError(
                f"no length target for {len(missing)} question(s), e.g. {missing[0]!r}"
            )
        if matched_depth < top_k:
            raise ValueError(f"matched_depth must be at least top_k ({top_k}), not {matched_depth}")
    jobs: list[QAJob] = []
    for q in questions:
        vector = list(embed(q.question))
        golds = q.acceptable
        # One retrieval per question at `top_k` for the constellation family: those
        # arms differ in how the Constellation is rendered and asked about, not in
        # what was retrieved, and sharing the object says so (contract 7). Only
        # the matched arm retrieves a second time, at `matched_depth` (`deeper`),
        # when its target is longer than that material.
        retrieved: RetrievalResult | None = None

        def once(question: str = q.question, vec: list[float] = vector) -> RetrievalResult:
            nonlocal retrieved
            if retrieved is None:
                retrieved = retrieve(
                    runtime,
                    vec,
                    query=question,
                    top_k=top_k,
                    record_firing=False,
                    **retrieve_kwargs,
                )
            return retrieved

        deep: RetrievalResult | None = None

        def deeper(question: str = q.question, vec: list[float] = vector) -> RetrievalResult:
            nonlocal deep
            if deep is None:
                deep = retrieve(
                    runtime,
                    vec,
                    query=question,
                    top_k=matched_depth,
                    record_firing=False,
                    **retrieve_kwargs,
                )
            return deep

        for arm in arms:
            attached: int | None = None
            shown: int | None = None
            base = base_arm(arm)
            system = system_prompt(arm)
            if base == "closed_book":
                context = ""
                prompt = f"Question: {q.question}"
            else:
                if base in ("passages", "passages_long"):
                    if passage_vectors is None:
                        raise ValueError("the passages arm needs passage vectors")
                    k = (
                        passage_k if base == "passages" else int(long_passage_k or 0)
                    )  # checked above
                    hits = nearest_passages(passage_vectors, vector, k)
                    context = build_context(list(passages), hits, top_k=k)
                elif base == "vector_only":
                    context = _vector_context(runtime, vector, top_k)
                elif base in ("constellation", "constellation_typed"):
                    # `constellation_typed` is the same retrieval rendered without
                    # the structural descriptors — the shipped list is 60% of
                    # those, and whether they cost the reader anything is a
                    # question this run can answer for free.
                    context = render_constellation(
                        once().constellation, typed_only=base == "constellation_typed"
                    )
                elif base == "constellation_sources":
                    assert source_index is not None  # checked above
                    context, attached = sources_text(
                        once().constellation, passages, source_index, passage_k
                    )
                elif base == "constellation_typed_matched":
                    assert length_targets is not None  # checked above
                    target = int(length_targets[q.qid])
                    full = once().constellation
                    # Cut from the Constellation the typed arm reads, so a shorter
                    # material is a prefix of that arm's; extend from a deeper one,
                    # whose ties may rank in another order (torch.topk).
                    source = (
                        full
                        if target <= len(render_constellation(full, typed_only=True))
                        else deeper().constellation
                    )
                    context, shown = fit_to_length(source, target)
                else:  # pragma: no cover - ALL_ARMS is checked above
                    raise ValueError(f"unknown arm {arm!r}")
                prompt = f"Material:\n{context}\n\nQuestion: {q.question}"
            jobs.append(
                QAJob(
                    result=QAAnswerResult(
                        qid=q.qid,
                        arm=arm,
                        question=q.question,
                        gold=q.answer,
                        answer="",
                        gold_in_context=bool(context) and _contains_any(context, golds),
                        attached_passages=attached,
                        question_type=q.question_type,
                        material_chars=len(context),
                        entities_shown=shown,
                        prompt_sha256=prompt_sha256(system, prompt),
                    ),
                    system=system,
                    prompt=prompt,
                    golds=list(golds),
                )
            )
    return jobs


# The two files a reader outside the project exchanges with the harness
# (PHX-1150): the prompts it is handed, and its answers to them. Both are
# gzipped JSON lines, a header first.
JOBS_KIND = "theogony.qa_jobs"
ANSWERS_KIND = "theogony.qa_answers"


def _write_jsonl_gz(path: Path, lines: Sequence[Mapping[str, Any]]) -> str:
    """Gzipped JSON lines with no time or name in the gzip header, so the same
    lines give the same bytes; returns their sha256."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz:
        for line in lines:
            gz.write((json.dumps(line, ensure_ascii=False) + "\n").encode("utf-8"))
    tmp.replace(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl_gz(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The header and the rows of a file `write_jobs` or a reader wrote."""
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        lines = [json.loads(line) for line in fh if line.strip()]
    if not lines:
        raise ValueError(f"{path}: no header")
    return lines[0], lines[1:]


def write_jobs(path: Path, settings: Mapping[str, Any], jobs: Sequence[QAJob]) -> str:
    """Every prompt of a run, for a reader outside the project (PHX-1150).

    The header holds the run's settings; each row the question, the arm, the
    system prompt, the prompt and its hash. The answer key stays here: the
    reader is handed what the model reads and nothing else. Returns the file's
    sha256, which the sitting that answers it can name in advance.
    """
    rows = [
        {
            "qid": j.result.qid,
            "arm": j.result.arm,
            "system": j.system,
            "prompt": j.prompt,
            "sha256": j.result.prompt_sha256,
        }
        for j in jobs
    ]
    return _write_jsonl_gz(path, [{"kind": JOBS_KIND, **settings, "jobs": len(rows)}, *rows])


def apply_reader_answers(
    jobs: Sequence[QAJob], header: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]
) -> list[QAAnswerResult]:
    """Score a reader's answers to exactly these prompts (PHX-1150).

    Every prompt must have one answer and every answer one prompt, matched by
    question and arm, and the hash the reader echoes must be the prompt's: an
    answer to another prompt — another build, other anchors, another tie order
    — is refused, not scored. Each row names the header's model, and
    `served_model` the revision the reader pinned.
    """
    if header.get("kind") != ANSWERS_KIND:
        raise ValueError(f"not a reader's answers: kind {header.get('kind')!r}")
    model = str(header["model"])
    revision = header.get("revision")
    served = f"{model}@{revision}" if revision else model
    by_key: dict[tuple[str, str], Mapping[str, Any]] = {}
    for row in rows:
        key = (str(row["qid"]), str(row["arm"]))
        if key in by_key:
            raise ValueError(f"two answers to question {key[0]!r}, arm {key[1]!r}")
        by_key[key] = row
    wanted = {(j.result.qid, j.result.arm) for j in jobs}
    missing, extra = wanted - by_key.keys(), by_key.keys() - wanted
    if missing or extra:
        raise ValueError(
            f"the answers do not match the prompts: {len(missing)} prompts unanswered, "
            f"{len(extra)} answers to prompts this run does not build"
        )
    other = [
        (j.result.qid, j.result.arm)
        for j in jobs
        if by_key[(j.result.qid, j.result.arm)].get("sha256") != j.result.prompt_sha256
    ]
    if other:
        raise ValueError(
            f"{len(other)} answers were given to other prompts than this run builds, e.g. "
            f"question {other[0][0]!r}, arm {other[0][1]!r}"
        )
    for job in jobs:
        answer = str(by_key[(job.result.qid, job.result.arm)].get("answer") or "").strip()
        job.result.answer, job.result.model, job.result.served_model = answer, model, served
        job.result.em, job.result.f1 = best_over_golds(answer, job.golds)
    return [j.result for j in jobs]


def prompt_sizes(jobs: Sequence[QAJob]) -> dict[str, dict[str, float]]:
    """Per arm, how much each prompt reads and how often its material holds the
    answer — counted before a run is paid for (PHX-1128's lesson, PHX-1131).

    Characters of the user prompt (material and question); the system prompt is
    a constant per arm and left out.
    """
    by_arm: dict[str, list[QAJob]] = {}
    for job in jobs:
        by_arm.setdefault(job.result.arm, []).append(job)
    out: dict[str, dict[str, float]] = {}
    for arm, mine in by_arm.items():
        chars = [len(j.prompt) for j in mine]
        row = {
            "questions": float(len(mine)),
            "mean_chars": float(np.mean(chars)),
            "median_chars": float(np.median(chars)),
            "max_chars": float(max(chars)),
            "gold_in_context": float(np.mean([j.result.gold_in_context for j in mine])),
        }
        attached = [
            j.result.attached_passages for j in mine if j.result.attached_passages is not None
        ]
        if attached:
            row["mean_attached_passages"] = float(np.mean(attached))
        material = [j.result.material_chars for j in mine if j.result.material_chars is not None]
        if material:
            row["mean_material_chars"] = float(np.mean(material))
        shown = [j.result.entities_shown for j in mine if j.result.entities_shown is not None]
        if shown:
            row["mean_entities_shown"] = float(np.mean(shown))
        out[arm] = row
    return out


def material_lengths(jobs: Sequence[QAJob]) -> dict[str, dict[str, int]]:
    """Per arm, question id -> characters of material: the targets a matched arm
    on another build is held to (PHX-1134)."""
    out: dict[str, dict[str, int]] = {}
    for job in jobs:
        chars = job.result.material_chars
        if chars is not None:
            out.setdefault(job.result.arm, {})[job.result.qid] = chars
    return out


def passage_length_curve(
    passage_vectors: np.ndarray,
    query_vectors: Sequence[Sequence[float]],
    questions: Sequence[QAQuestion],
    passages: Sequence[QAPassage],
    *,
    max_k: int,
) -> list[dict[str, float]]:
    """For k = 1..max_k: the mean characters of a top-k passages prompt over the
    questions, and how often it holds the answer — what a passage budget must be
    to read as much as another arm does (PHX-1131)."""
    tops = [nearest_passages(passage_vectors, v, max_k) for v in query_vectors]
    curve: list[dict[str, float]] = []
    for k in range(1, max_k + 1):
        chars: list[int] = []
        found: list[bool] = []
        for q, hits in zip(questions, tops, strict=True):
            context = build_context(list(passages), hits[:k], top_k=k)
            chars.append(len(f"Material:\n{context}\n\nQuestion: {q.question}"))
            found.append(bool(context) and _contains_any(context, q.acceptable))
        curve.append(
            {
                "k": float(k),
                "mean_chars": float(np.mean(chars)),
                "gold_in_context": float(np.mean(found)),
            }
        )
    return curve


def matched_passage_k(curve: Sequence[Mapping[str, float]], target_mean_chars: float) -> int | None:
    """The smallest k whose prompts read on average at least ``target_mean_chars``;
    None when no k of the curve does, so a budget that reads less is never
    reported as matched."""
    for row in curve:
        if row["mean_chars"] >= target_mean_chars:
            return int(row["k"])
    return None


async def _ask(
    llm: Any, system: str, prompt: str, semaphore: asyncio.Semaphore, max_output_tokens: int
) -> tuple[str, str | None, str | None]:
    async with semaphore:
        for attempt in range(3):
            try:
                raw = await llm.complete(
                    prompt, system=system, max_output_tokens=max_output_tokens, temperature=0.0
                )
                text = (getattr(raw, "text", None) or str(raw)).strip()
                return text, answered_by(raw, llm), served_by(raw)
            except RunMustStop:
                raise  # the run cannot pay for the next call: no answer, no retry (PHX-1124)
            except Exception:  # noqa: BLE001 - a transient provider error is not a result
                if attempt == 2:
                    return "", None, None
                await asyncio.sleep(2.0 * (attempt + 1))
        return "", None, None


async def answer_qa_set(
    runtime: MeshRuntime,
    embed: Callable[[str], Sequence[float]],
    llm: Any,
    questions: Sequence[QAQuestion],
    passages: Sequence[QAPassage],
    passage_vectors: np.ndarray | None,
    *,
    arms: Sequence[str] = QA_ARMS,
    top_k: int = DEFAULT_TOP_K,
    passage_k: int = DEFAULT_PASSAGE_K,
    long_passage_k: int | None = None,
    concurrency: int = 8,
    max_output_tokens: int = 48,
    source_index: SourceIndex | None = None,
    length_targets: Mapping[str, int] | None = None,
    matched_depth: int = DEFAULT_MATCHED_DEPTH,
    **retrieve_kwargs: Any,
) -> list[QAAnswerResult]:
    """Ask every question once per arm, concurrently, and score EM / F1.

    Retrieval never records a firing: a benchmark must not change the substrate
    it measures (PHX-1101). `retrieve_kwargs` reach the constellation arms only.
    """
    runtime.rebuild_csr()
    if source_index is None and any(a.startswith("constellation_sources") for a in arms):
        source_index = SourceIndex.from_runtime(runtime)
    jobs = build_qa_jobs(
        runtime,
        embed,
        questions,
        passages,
        passage_vectors,
        arms=arms,
        top_k=top_k,
        passage_k=passage_k,
        long_passage_k=long_passage_k,
        source_index=source_index,
        length_targets=length_targets,
        matched_depth=matched_depth,
        **retrieve_kwargs,
    )
    semaphore = asyncio.Semaphore(max(1, concurrency))
    answers = await asyncio.gather(
        *(_ask(llm, j.system, j.prompt, semaphore, max_output_tokens) for j in jobs)
    )
    for job, (answer, model, served) in zip(jobs, answers, strict=True):
        job.result.answer, job.result.model, job.result.served_model = answer, model, served
        job.result.em, job.result.f1 = best_over_golds(answer, job.golds)
    return [j.result for j in jobs]


_YEAR = re.compile(r"\b\d{3,4}\b")


def answer_kind(gold: str) -> str:
    """`yes_no`, `date` or `entity` — by the shape of the gold answer.

    The three behave differently enough under a graph context that one total
    hides all of it (PHX-1110): on 2WikiMultihopQA the typed Constellation beat
    five passages by 5.6 points on entity answers, fell 20 points *below the
    model's unaided prior* on yes/no questions, and carried almost none of the
    dates. A year anywhere in the gold string counts as a date.
    """
    text = gold.strip().lower()
    if text in ("yes", "no"):
        return "yes_no"
    return "date" if _YEAR.search(text) else "entity"


def summarise_by_kind(results: Sequence[QAAnswerResult]) -> dict[str, dict[str, dict[str, float]]]:
    """Per answer kind and arm: questions, exact match, F1, and the ceiling.

    ``{kind: {arm: {"questions", "exact_match", "f1", "gold_in_context"}}}`` —
    the ceiling (how often the answer stood in the material) beside the score,
    because PHX-1114 asks whether an arm fails to find or fails to read.
    """
    table = _rows_by_group(results, lambda r: (answer_kind(r.gold),))
    return {kind: {arm: _stats(rows) for arm, rows in arms.items()} for kind, arms in table.items()}


def _rows_by_group(
    results: Sequence[QAAnswerResult], groups_of: Callable[[QAAnswerResult], Sequence[str]]
) -> dict[str, dict[str, list[QAAnswerResult]]]:
    table: dict[str, dict[str, list[QAAnswerResult]]] = {}
    for r in results:
        for group in groups_of(r):
            table.setdefault(group, {}).setdefault(r.arm, []).append(r)
    return table


def _stats(rows: Sequence[QAAnswerResult]) -> dict[str, float]:
    return {
        "questions": float(len(rows)),
        "exact_match": sum(r.em for r in rows) / len(rows),
        "f1": sum(r.f1 for r in rows) / len(rows),
        "gold_in_context": sum(1.0 for r in rows if r.gold_in_context) / len(rows),
    }


def _type_groups(
    results: Sequence[QAAnswerResult], pooled: Mapping[str, Collection[str]] | None
) -> dict[str, tuple[str, ...]]:
    """Group name -> the question types it holds: every type on its own, most
    questions first, then the pools.

    A pool named like a type would put two sets of questions under one row and
    report neither, so it is refused — against the types the pools name as well
    as the ones these results hold, so that a slice of a run which happens to
    lack the type does not pass what the whole run would refuse.
    """
    counts: dict[str, set[str]] = {}
    for r in results:
        if r.question_type:
            counts.setdefault(r.question_type, set()).add(r.qid)
    types = sorted(counts, key=lambda t: (-len(counts[t]), t))
    groups: dict[str, tuple[str, ...]] = {t: (t,) for t in types}
    pools = dict(pooled or {})
    named = set(types) | {t for members in pools.values() for t in members}
    for name, members in pools.items():
        if name in named:
            raise ValueError(f"the pool {name!r} bears the name of a question type")
        held = tuple(t for t in types if t in members)
        if held:
            groups[name] = held
    return groups


def summarise_by_type(
    results: Sequence[QAAnswerResult], *, pooled: Mapping[str, Collection[str]] | None = None
) -> dict[str, dict[str, dict[str, float]]]:
    """`summarise_by_kind`, by the dataset's question type instead of the gold's shape.

    The kind says what the answer looks like; the type says what the question
    asks for. On 2WikiMultihopQA the edges of the mesh were worth eleven points
    where the question does not name its answer and cost ten on plain
    comparisons, and the one total, +3.6, said neither (PHX-1127).
    `pooled` adds rows that hold several types (`qa_datasets.POOLED_TYPES`).
    Results without a type are left out; a run with none returns ``{}``.

    One figure more than by kind: `exact_match_where_found`, the exact match on
    the questions whose answer stood in the material. It is left out where the
    answer stood in none — the prior's arm has no material — because an arm
    that found nothing has no rate at which it read, and a zero would say it
    had one. The rate is over each arm's own found questions, so two arms'
    rates are not over the same questions; `paired_by_found` compares them
    where both found the answer.
    """
    groups = _type_groups(results, pooled)
    table = _rows_by_group(
        results,
        lambda r: [name for name, held in groups.items() if r.question_type in held],
    )
    return {
        name: {arm: _stats_where_found(rows) for arm, rows in table[name].items()}
        for name in groups
    }


def _stats_where_found(rows: Sequence[QAAnswerResult]) -> dict[str, float]:
    stats = _stats(rows)
    found = [r for r in rows if r.gold_in_context]
    if found:
        stats["exact_match_where_found"] = sum(r.em for r in found) / len(found)
    return stats


#: The three tables a run is printed in by question type: the score, how often
#: the answer was found, and how much of the found was read out.
BY_TYPE_TABLES: tuple[tuple[str, str], ...] = (
    ("exact_match", "exact match by question type"),
    ("gold_in_context", "answer in the material, by question type"),
    ("exact_match_where_found", "exact match where the answer was in the material"),
)


def by_type_lines(
    by_type: Mapping[str, Mapping[str, Mapping[str, float]]],
    arms: Sequence[str],
    *,
    metric: str = "exact_match",
) -> list[str]:
    """`summarise_by_type` as text: one row per arm, one column per type or pool.

    Arms as rows: four of the eight share their first fourteen letters, and a
    column header cut to fit no longer told them apart. A dash where an arm has
    no such figure — no rows in the group, or nothing found to be read out.
    """
    names = list(by_type)
    width = max((len(a) for a in (*arms, "questions")), default=0) + 2
    # the most any arm answered: one arm short of rows must not shrink the count
    counts = [max(int(stats["questions"]) for stats in by_type[name].values()) for name in names]

    def cell(name: str, arm: str) -> str:
        value = by_type[name].get(arm, {}).get(metric)
        return f"{'-':>17s}" if value is None else f"{value:>17.1%}"

    return [
        " " * width + " ".join(f"{name:>17s}" for name in names),
        f"{'questions':<{width}}" + " ".join(f"{n:>17d}" for n in counts),
        *(f"{arm:<{width}}" + " ".join(cell(name, arm) for name in names) for arm in arms),
    ]


def paired_by_type(
    results: Sequence[QAAnswerResult],
    *,
    arm: str,
    baseline: str,
    pooled: Mapping[str, Collection[str]] | None = None,
) -> dict[str, dict[str, float]]:
    """`paired_qa` on each question type, then on each pool of them."""
    out: dict[str, dict[str, float]] = {}
    for name, held in _type_groups(results, pooled).items():
        subset = [r for r in results if r.question_type in held]
        pair = paired_qa(subset, arm=arm, baseline=baseline)
        if pair["questions"]:
            out[name] = pair
    return out


_FOUND_CELLS = ("both", "arm_only", "baseline_only", "neither")


def paired_by_found(
    results: Sequence[QAAnswerResult], *, arm: str, baseline: str
) -> dict[str, dict[str, float]]:
    """`paired_qa`, split by which of the two arms had the answer in its material.

    Two arms' reading rates are each over the questions that arm found, which
    are not the same questions; where both found the answer they can be
    compared. On 2Wiki's questions that do not name their answer the typed
    Constellation and five passages are even there (17 better, 19 worse), and
    the Constellation's lead is the 178 questions only it found against the 65
    only the passages did (PHX-1127). `neither` is where both materials lack
    the answer: what an arm scores there it has from the model's own
    knowledge, or has lost of it.
    """
    by = {(r.qid, r.arm): r for r in results}
    cells: dict[str, list[QAAnswerResult]] = {}
    for qid in sorted({r.qid for r in results}):
        a, b = by.get((qid, arm)), by.get((qid, baseline))
        if a is None or b is None:
            continue
        if a.gold_in_context:
            cell = "both" if b.gold_in_context else "arm_only"
        else:
            cell = "baseline_only" if b.gold_in_context else "neither"
        cells.setdefault(cell, []).extend((a, b))
    return {
        cell: paired_qa(cells[cell], arm=arm, baseline=baseline)
        for cell in _FOUND_CELLS
        if cell in cells
    }


def by_type_report(
    results: Sequence[QAAnswerResult],
    *,
    pooled: Mapping[str, Collection[str]] | None = None,
    pairs: Sequence[tuple[str, str]] = QA_PAIRS,
) -> dict[str, Any]:
    """A run read by question type: what the harness writes with a run, and what
    `scripts/mesh_qa_by_type.py` reads out of a finished one.

    `by_type` is `summarise_by_type`. `paired_by_type` is `paired_by_type` for
    every pair both of whose arms ran. `paired_in_pool` reads each pool once
    more, by which arm found the answer (`paired_by_found`) and by the shape
    of the gold (`paired_by_kind`): a pool is itself a total, and the first
    one drawn here hid that the lead on its entity answers reverses on its 52
    dates. Empty tables for a run without question types.
    """
    arms = {r.arm for r in results}
    pools = {
        name: held for name, held in _type_groups(results, pooled).items() if name in (pooled or {})
    }
    paired: dict[str, dict[str, dict[str, float]]] = {}
    in_pool: dict[str, dict[str, dict[str, dict[str, dict[str, float]]]]] = {}
    for arm, base in pairs:
        if arm not in arms or base not in arms:
            continue
        by_type = paired_by_type(results, arm=arm, baseline=base, pooled=pooled)
        if not by_type:
            continue
        key = f"{arm}_vs_{base}"
        paired[key] = by_type
        in_pool[key] = {}
        for name, held in pools.items():
            subset = [r for r in results if r.question_type in held]
            in_pool[key][name] = {
                "by_found": paired_by_found(subset, arm=arm, baseline=base),
                "by_kind": paired_by_kind(subset, arm=arm, baseline=base),
            }
    return {
        "by_type": summarise_by_type(results, pooled=pooled),
        "paired_by_type": paired,
        "paired_in_pool": in_pool,
    }


def pair_by_type_lines(
    by_type: Mapping[str, Mapping[str, float]],
    in_pool: Mapping[str, Mapping[str, Mapping[str, Mapping[str, float]]]],
) -> list[str]:
    """One pair of `by_type_report` as text: the types and pools, then each
    pool by where the answer stood and by the shape of the gold. Exact match,
    better / worse."""

    def cells(table: Mapping[str, Mapping[str, float]], *, p: bool) -> str:
        return " · ".join(
            f"{name} {t['em_better']:.0f}/{t['em_worse']:.0f}"
            + (f" (p={t['p_em']:.2g})" if p else "")
            for name, t in table.items()
        )

    lines = [f"    by type: {cells(by_type, p=True)}"]
    for pool, splits in in_pool.items():
        lines.append(f"    {pool}, by where the answer stood: {cells(splits['by_found'], p=False)}")
        lines.append(f"    {pool}, by answer kind: {cells(splits['by_kind'], p=False)}")
    return lines


def recorded_name_anchors(run: Mapping[str, Any]) -> dict[str, Any]:
    """The name anchors a run file or lengths file was retrieved with.

    A file written before PHX-1147 names no anchors, or records ``None`` for an
    unset span: those were the narrow anchors, spans of three, A-Z, the tokens
    joined. Since PHX-1147 an unset flag means the wide ones, and a file records
    the anchors it used, so two files from either side of 2026-12-01 differ here
    even when no flag did.
    """
    span = run.get("name_anchor_span")
    return {
        "name_anchor_span": 3 if span is None else int(span),
        "name_anchor_unicode": bool(run.get("name_anchor_unicode") or False),
        "name_anchor_raw_spans": bool(run.get("name_anchor_raw_spans") or False),
    }


def results_from_run(
    run: Mapping[str, Any],
    *,
    question_types: Mapping[str, str] | None = None,
    arm_suffix: str = "",
) -> list[QAAnswerResult]:
    """The answer rows of a run file of `scripts/mesh_qa_constellation.py`, as results.

    A row's own `question_type` is used where it has one; a run written before
    PHX-1127 has none and takes it from `question_types` (question id -> type,
    `qa_datasets.question_types`). `arm_suffix` tells the arms of two runs apart
    when they are paired question for question. Question ids are read as
    strings, as the dataset loader keys them, whatever the file holds.
    """
    types = question_types or {}
    return [
        QAAnswerResult(
            qid=str(a["qid"]),
            arm=f"{a['arm']}{arm_suffix}",
            question=a["question"],
            gold=a["gold"],
            answer=a["answer"],
            em=a["em"],
            f1=a["f1"],
            gold_in_context=a["gold_in_context"],
            attached_passages=a.get("attached_passages"),
            model=a.get("model"),
            served_model=a.get("served_model"),
            material_chars=a.get("material_chars"),
            entities_shown=a.get("entities_shown"),
            question_type=a.get("question_type") or types.get(str(a["qid"])),
            prompt_sha256=a.get("prompt_sha256"),
        )
        for a in run["answers"]
    ]


def sign_test_p(better: int, worse: int) -> float:
    """Exact two-sided sign test on the discordant pairs (McNemar without the
    normal approximation), which is the right test when both arms answered
    the same questions."""
    n = better + worse
    if n == 0:
        return 1.0
    k = min(better, worse)
    # Integer over integer: Python divides big ints exactly and rounds once, where
    # float(2**n) overflows past n = 1,023 (a mention audit of 2,000 moves did).
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return float(min(1.0, 2.0 * tail))


def paired_by_kind(
    results: Sequence[QAAnswerResult], *, arm: str, baseline: str
) -> dict[str, dict[str, float]]:
    """`paired_qa` on each answer kind, and on everything that is not yes/no.

    PHX-1113's finish line is two numbers from one run: the variant on the
    yes/no questions, and what it costs on the other 890 — so the pairing has
    to be read by kind, not only overall.
    """
    out: dict[str, dict[str, float]] = {}
    for kind in ("entity", "yes_no", "date"):
        subset = [r for r in results if answer_kind(r.gold) == kind]
        if subset:
            out[kind] = paired_qa(subset, arm=arm, baseline=baseline)
    rest = [r for r in results if answer_kind(r.gold) != "yes_no"]
    if rest:
        out["not_yes_no"] = paired_qa(rest, arm=arm, baseline=baseline)
    return out


def paired_qa(
    results: Sequence[QAAnswerResult], *, arm: str, baseline: str = "closed_book"
) -> dict[str, float]:
    """Question for question: how often `arm` beats `baseline` on EM and on F1.

    Totals move with the model's mood; the pairing does not. `p_em` is the sign
    test on the EM-discordant questions — the statistic PHX-1089 reported.
    """
    by: dict[tuple[str, str], QAAnswerResult] = {(r.qid, r.arm): r for r in results}
    qids = sorted({r.qid for r in results})
    em_better = em_worse = f1_better = f1_worse = paired = 0
    for qid in qids:
        a, b = by.get((qid, arm)), by.get((qid, baseline))
        if a is None or b is None:
            continue
        paired += 1
        em_better += a.em > b.em
        em_worse += a.em < b.em
        f1_better += a.f1 > b.f1 + 1e-9
        f1_worse += a.f1 < b.f1 - 1e-9
    return {
        "questions": float(paired),
        "em_better": float(em_better),
        "em_worse": float(em_worse),
        "em_equal": float(paired - em_better - em_worse),
        "p_em": sign_test_p(em_better, em_worse),
        "f1_better": float(f1_better),
        "f1_worse": float(f1_worse),
        "f1_equal": float(paired - f1_better - f1_worse),
        "p_f1": sign_test_p(f1_better, f1_worse),
    }


__all__ = [
    "ALL_ARMS",
    "ANSWERS_KIND",
    "BY_TYPE_TABLES",
    "DEFAULT_MATCHED_DEPTH",
    "DEFAULT_PASSAGE_K",
    "EXTRA_ARMS",
    "FAIRNESS_ARMS",
    "JOBS_KIND",
    "MATCHED_ARMS",
    "PRIOR_ARMS",
    "QA_ARMS",
    "QA_PAIRS",
    "QAJob",
    "SourceIndex",
    "ReplayIngestReport",
    "ReplayReadingProvider",
    "answer_kind",
    "answer_qa_set",
    "apply_reader_answers",
    "base_arm",
    "build_qa_jobs",
    "constellation_prefix",
    "by_type_lines",
    "by_type_report",
    "ingest_cached_readings",
    "load_readings",
    "matched_passage_k",
    "material_lengths",
    "nearest_passages",
    "pair_by_type_lines",
    "paired_by_found",
    "paired_by_kind",
    "paired_by_type",
    "paired_qa",
    "paragraph_of",
    "passage_length_curve",
    "prompt_sha256",
    "prompt_sizes",
    "read_jsonl_gz",
    "reading_key",
    "readings_by_paragraph",
    "results_from_run",
    "seed_touching_entities",
    "sign_test_p",
    "sources_text",
    "summarise_by_kind",
    "summarise_by_type",
    "fit_to_length",
    "system_prompt",
    "unit_rows",
    "write_jobs",
]
