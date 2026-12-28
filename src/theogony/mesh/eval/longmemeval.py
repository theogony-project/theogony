"""LongMemEval as dated paragraphs, one history per question (PHX-1152).

Every answer figure in the record is about a corpus that never changes.
LongMemEval (Wu et al., arXiv 2410.10813, MIT) asks about facts a user stated
over weeks of chat sessions: some are later replaced, some are spread over up to
six sessions, some need the dates the sessions carry. This module turns its
release into what the answer harness already reads, `QAPassage` and
`QAQuestion`, and adds the three things that harness has no place for: the
session's date, the evidence sessions as a ceiling, and a declined answer.

What it does to the release, each for a reason counted on the file (PHX-1152):

- **One history is one corpus.** Each question has its own user, and two users'
  "my car" are different cars. Histories are never merged into one mesh.
- **The user's turns only.** On the three measured types the evidence stands in
  the user's turns on 319 of 320 answerable questions; the assistant's turns are
  seven eighths of the text. Every arm reads the same turns.
- **Sessions in the order of their dates.** The release says they are sorted;
  for the knowledge-update and temporal-reasoning questions they are not.
  The reader accrues descriptions in reading order, so the order is material.
- **The date stands in the paragraph's text.** Nothing else in the substrate
  would carry it to an answer: `SourceProvenance.extracted_at` and an edge's
  `valid_from` are the time of the read. It stands in `text`, not `title`,
  because the readings cache is keyed by the text alone, and a filler session
  that two histories hold on two dates must not share one reading.

Nothing here downloads or calls a model.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from theogony.mesh.eval.qa_answers import QAAnswerResult, _normalise, build_context
from theogony.mesh.eval.qa_mesh import (
    QAJob,
    SourceIndex,
    build_qa_jobs,
    matched_passage_k,
    passage_length_curve,
    prompt_sha256,
    system_prompt,
)
from theogony.mesh.eval.qa_retrieval import QAPassage, QAQuestion
from theogony.mesh.runtime.oneiros_tick import MeshRuntime

RELEASE_URL = (
    "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/"
    "98d7416c24c778c2fee6e6f3006e7a073259d48f/"
)
#: The files of that revision, by sha256. A file of one of these names with
#: another hash is refused: the counts and the registration are about these.
RELEASE_SHA256 = {
    "longmemeval_oracle.json": "821a2034d219ab45846873dd14c14f12cfe7776e73527a483f9dac095d38620c",
    "longmemeval_s_cleaned.json": (
        "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"
    ),
}
#: Change over time and spread over sources. The three single-session types ask
#: one session for one fact, or for a preference no key can score.
MEASURED_TYPES = ("knowledge-update", "temporal-reasoning", "multi-session")
#: A session longer than this is read as several paragraphs. The longest is
#: 76,560 characters of pasted text, whose reading would not fit a reply.
MAX_PARAGRAPH_CHARS = 2000

#: One sentence for every arm, closed book included, so that declining is
#: offered to all of them alike. The reply is scored by `declined`.
DECLINE = "If you cannot tell the answer, reply UNKNOWN."
HISTORY_ARM = "history_yn"
TYPED_ARM, SOURCES_ARM = "constellation_typed_yn", "constellation_sources_yn"
#: The passages arm, once at the length of each mesh arm.
PASSAGES_AT = {
    TYPED_ARM: "passages_long_yn@typed",
    SOURCES_ARM: "passages_long_yn@sources",
}


@dataclass
class HistoryQuestion:
    """One question, the history it is asked of, and what of it holds the answer."""

    #: `question.gold_idxs` are the paragraphs with a turn the release marks as
    #: evidence; empty on most of the unanswerable questions.
    question: QAQuestion
    passages: list[QAPassage]
    #: The question without the date it was asked on, for the embedder.
    bare_question: str
    #: Session of each passage, and the marked passages of each evidence session.
    sessions: list[str]
    evidence: dict[str, set[int]] = field(default_factory=dict)
    #: The release's `_abs` questions: nothing in the history answers them.
    unanswerable: bool = False
    #: A form of the gold that is more than a number stands in the evidence, so
    #: `gold_in_context` means something. A bare "3" is in any long text.
    gold_is_span: bool = False

    def evidence_held(self, shown: Collection[int]) -> bool:
        """Whether every evidence session has a marked passage among ``shown``.

        The ceiling of an arm on questions whose answer no passage states: a
        count, a difference of dates, an order.
        """
        return bool(self.evidence) and all(marked & set(shown) for marked in self.evidence.values())


# ---------------------------------------------------------------------------
# Sessions to paragraphs
# ---------------------------------------------------------------------------


def session_time(stamp: str) -> datetime:
    """``2023/05/20 (Sat) 02:21`` as the release writes it."""
    return datetime.strptime(re.sub(r"\s*\(\w+\)\s*", " ", stamp.strip()), "%Y/%m/%d %H:%M")


def _cut(text: str, limit: int) -> list[str]:
    """``text`` in pieces of at most ``limit``: at line and sentence ends, then
    at spaces, and inside a word only when the word alone is longer."""
    for boundary in (r"\n|(?<=[.!?])\s+", r"\s+"):
        parts = [p for p in re.split(boundary, text) if p]
        if len(parts) > 1:
            pieces = [piece for part in parts for piece in _fit(part, limit)]
            return _pack(pieces, limit, " ")
    return [text[i : i + limit] for i in range(0, len(text), limit)]


def _fit(text: str, limit: int) -> list[str]:
    return [text] if len(text) <= limit else _cut(text, limit)


def _pack(pieces: Sequence[str], limit: int, joint: str) -> list[str]:
    out: list[str] = []
    for piece in pieces:
        if out and len(out[-1]) + len(joint) + len(piece) <= limit:
            out[-1] = f"{out[-1]}{joint}{piece}"
        else:
            out.append(piece)
    return out


def session_paragraphs(
    turns: Sequence[dict[str, Any]], when: datetime, *, max_chars: int = MAX_PARAGRAPH_CHARS
) -> list[tuple[str, bool]]:
    """The user's turns of one session as paragraphs, each with its date, and
    whether a turn the release marks as evidence is in it.

    No paragraph holds a blank line, because the reader splits on them and its
    paragraph numbers must be the passage list's.
    """
    pieces: list[tuple[str, bool]] = []
    for turn in turns:
        text = re.sub(r"\s*\n\s*", "\n", str(turn.get("content") or "").strip())
        if turn.get("role") != "user" or not text:
            continue
        pieces += [(piece, bool(turn.get("has_answer"))) for piece in _fit(text, max_chars)]
    packed: list[tuple[str, bool]] = []
    for piece, marked in pieces:
        if packed and len(packed[-1][0]) + 1 + len(piece) <= max_chars:
            packed[-1] = (f"{packed[-1][0]}\n{piece}", packed[-1][1] or marked)
        else:
            packed.append((piece, marked))
    head = f"On {when:%Y-%m-%d} ({when:%A}) at {when:%H:%M}"
    return [
        (
            f"{head}{f', part {n} of {len(packed)}' if len(packed) > 1 else ''}, "
            f"the user said: {text}",
            marked,
        )
        for n, (text, marked) in enumerate(packed, 1)
    ]


# ---------------------------------------------------------------------------
# The answer key
# ---------------------------------------------------------------------------

# fmt: off
_NUMBER_WORDS = (
    "zero", "one", "two", "three", "four", "five", "six",
    "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
    "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty",
)
# fmt: on
_NUMBER = re.compile(rf"\$?\d[\d,]*(?:\.\d+)?%?|\b(?:{'|'.join(_NUMBER_WORDS)})\b", re.IGNORECASE)
_ALSO = re.compile(r"^(.+?)\.\s+(.+?)\s*\(including the last day\) is also acceptable\.?$")
_RANGE = re.compile(r"^(.+?)\.\s+Answers ranging from (\d+) (\w+) to (\d+) \w+ are also")
_OR = re.compile(r"^(.+?)\s*\(or ([^,)]+)[^)]*\)\s*\.?$")
_ASIDE = re.compile(r"\s*\([^)]*\)")


def _other_spelling(text: str) -> str | None:
    """The first number of ``text`` in digits where it was a word, or the reverse."""
    match = _NUMBER.search(text)
    if match is None:
        return None
    number = match.group(0).lower()
    if number in _NUMBER_WORDS:
        other = str(_NUMBER_WORDS.index(number))
    elif number.isdigit() and int(number) < len(_NUMBER_WORDS):
        other = _NUMBER_WORDS[int(number)]
    else:
        return None
    return f"{text[: match.start()]}{other}{text[match.end() :]}"


def gold_forms(question: str, answer: object) -> list[str]:
    """The key's answer and the other forms it accepts, the key's own first.

    The release writes its alternatives as prose: "14 days. 15 days (including
    the last day) is also acceptable", "25 minutes and 50 seconds (or 25:50)".
    Exact match against that sentence scores every right answer as wrong, the
    failure PopQA's key caused before (PHX-1089). A question that asks "how
    many" once also accepts the bare number, in digits or as a word.
    """
    text = str(answer).strip()
    forms = [text]
    if match := _ALSO.match(text):
        forms += [match.group(1), match.group(2)]
    elif match := _RANGE.match(text):
        low, high = int(match.group(2)), int(match.group(4))
        forms += [match.group(1), *(f"{n} {match.group(3)}" for n in range(low, high + 1))]
    elif match := _OR.match(text):
        forms += [match.group(1), match.group(2)]
    elif _ASIDE.search(text):
        forms.append(_ASIDE.sub("", text))
    if match := re.match(r"(yes|no)\b", text, re.IGNORECASE):
        forms.append(match.group(1))
    forms += [f.removesuffix(" ago") for f in forms if f.endswith(" ago")]
    if len(re.findall(r"\bhow many\b", question.lower())) == 1:
        for form in list(forms[1:] or forms):
            numbers = _NUMBER.findall(re.split(r"(?<=[.!?])\s", form)[0])
            if len(numbers) == 1:
                forms.append(numbers[0])
    forms += [other for f in list(forms) if (other := _other_spelling(f))]
    return list(dict.fromkeys(f for f in forms if f))


def _is_number(form: str) -> bool:
    return all(w.isdigit() or w in _NUMBER_WORDS for w in _normalise(form).split())


def _stands_in(form: str, text: str) -> bool:
    return f" {_normalise(form)} " in f" {_normalise(text)} "


# ---------------------------------------------------------------------------
# The release
# ---------------------------------------------------------------------------


def history_question(
    row: dict[str, Any], *, max_chars: int = MAX_PARAGRAPH_CHARS
) -> HistoryQuestion:
    """One row of the release as a question over its own dated paragraphs."""
    dated = sorted(
        zip(
            (session_time(d) for d in row["haystack_dates"]),
            row["haystack_session_ids"],
            row["haystack_sessions"],
            strict=True,
        ),
        key=lambda s: s[0],
    )
    passages: list[QAPassage] = []
    sessions: list[str] = []
    evidence: dict[str, set[int]] = {}
    for when, session_id, turns in dated:
        for text, marked in session_paragraphs(turns, when, max_chars=max_chars):
            if marked:
                evidence.setdefault(str(session_id), set()).add(len(passages))
            passages.append(QAPassage(idx=len(passages), title="Chat session", text=text))
            sessions.append(str(session_id))
    asked = session_time(row["question_date"])
    bare = str(row["question"]).strip()
    forms = gold_forms(bare, row["answer"])
    gold_idxs = set().union(*evidence.values()) if evidence else set()
    held = "\n".join(passages[i].text for i in sorted(gold_idxs))
    return HistoryQuestion(
        question=QAQuestion(
            qid=str(row["question_id"]),
            # In lower case: retrieval looks a capitalised word of the question
            # up as a name, and "Tuesday" is not what the question is about.
            question=f"(today is {asked:%A}, {asked:%Y-%m-%d}) ".lower() + bare,
            answer=forms[0],
            gold_idxs=gold_idxs,
            answer_aliases=forms[1:],
            question_type=str(row["question_type"]),
        ),
        passages=passages,
        bare_question=bare,
        sessions=sessions,
        evidence=evidence,
        unanswerable=str(row["question_id"]).endswith("_abs"),
        gold_is_span=any(not _is_number(f) and _stands_in(f, held) for f in forms),
    )


def load_histories(
    path: Path,
    *,
    types: Collection[str] = MEASURED_TYPES,
    max_chars: int = MAX_PARAGRAPH_CHARS,
) -> list[HistoryQuestion]:
    """The questions of ``types``, each with its history, in the file's order."""
    if not path.exists():
        raise FileNotFoundError(f"{path} is not there; the release is at {RELEASE_URL}")
    raw = path.read_bytes()
    expected = RELEASE_SHA256.get(path.name)
    if expected and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"{path} is not the pinned release file {RELEASE_URL}{path.name}")
    return [
        history_question(row, max_chars=max_chars)
        for row in json.loads(raw)
        if row["question_type"] in types
    ]


# ---------------------------------------------------------------------------
# What the harness has no place for: the whole history, and declining
# ---------------------------------------------------------------------------


def with_decline(job: QAJob) -> QAJob:
    """The same prompt with the `DECLINE` sentence, and the hash of what is sent."""
    system = f"{job.system} {DECLINE}"
    result = replace(job.result, prompt_sha256=prompt_sha256(system, job.prompt))
    return replace(job, system=system, result=result)


def history_job(history: HistoryQuestion) -> QAJob:
    """The whole history in its order, under the prompt of the passages arm."""
    q = history.question
    context = build_context(
        history.passages, list(range(len(history.passages))), top_k=len(history.passages)
    )
    system = system_prompt("passages_yn")
    prompt = f"Material:\n{context}\n\nQuestion: {q.question}"
    return QAJob(
        result=QAAnswerResult(
            qid=q.qid,
            arm=HISTORY_ARM,
            question=q.question,
            gold=q.answer,
            answer="",
            gold_in_context=any(_stands_in(g, context) for g in q.acceptable),
            question_type=q.question_type,
            material_chars=len(context),
            prompt_sha256=prompt_sha256(system, prompt),
        ),
        system=system,
        prompt=prompt,
        golds=q.acceptable,
    )


def history_jobs(
    history: HistoryQuestion,
    runtime: MeshRuntime,
    passage_vectors: np.ndarray,
    query_vector: Sequence[float],
) -> list[QAJob]:
    """The six registered prompts of one history, from the mesh read from it.

    Retrieval is at `retrieve()`'s defaults. Each passages arm takes the fewest
    nearest paragraphs whose prompt is at least as long as the mesh arm's it is
    paired with, chosen for this question and not for the mean of a run.
    """
    questions, passages = [history.question], history.passages

    def embed(_text: str) -> Sequence[float]:
        return query_vector

    runtime.rebuild_csr()
    jobs = build_qa_jobs(
        runtime,
        embed,
        questions,
        passages,
        None,
        arms=("closed_book", TYPED_ARM, SOURCES_ARM),
        source_index=SourceIndex.from_runtime(runtime),
    )
    curve = passage_length_curve(
        passage_vectors, [query_vector], questions, passages, max_k=len(passages)
    )
    for paired in list(jobs[1:]):
        k = matched_passage_k(curve, len(paired.prompt))
        if k is None:
            raise ValueError(
                f"{history.question.qid}: the whole history is shorter than the material of "
                f"{paired.result.arm}, so no number of paragraphs reads as much"
            )
        (job,) = build_qa_jobs(
            runtime,
            embed,
            questions,
            passages,
            passage_vectors,
            arms=("passages_long_yn",),
            long_passage_k=k,
        )
        jobs.append(replace(job, result=replace(job.result, arm=PASSAGES_AT[paired.result.arm])))
    return [with_decline(job) for job in (*jobs, history_job(history))]


def shown_passages(history: HistoryQuestion, job: QAJob) -> list[int]:
    """The paragraphs a prompt shows, read off the prompt itself."""
    return [p.idx for p in history.passages if p.text in job.prompt]


def declined(answer: str) -> bool:
    """Whether a reply is the one `DECLINE` asks for, and nothing beside it."""
    return _normalise(answer) == "unknown"


__all__ = [
    "DECLINE",
    "HISTORY_ARM",
    "MAX_PARAGRAPH_CHARS",
    "MEASURED_TYPES",
    "PASSAGES_AT",
    "RELEASE_SHA256",
    "RELEASE_URL",
    "SOURCES_ARM",
    "TYPED_ARM",
    "HistoryQuestion",
    "declined",
    "gold_forms",
    "history_job",
    "history_jobs",
    "history_question",
    "load_histories",
    "session_paragraphs",
    "session_time",
    "shown_passages",
    "with_decline",
]
