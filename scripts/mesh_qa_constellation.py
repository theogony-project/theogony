#!/usr/bin/env python
"""Does the graph help answering where the model does not know the corpus? (PHX-1110)

    scripts/mesh_qa_constellation.py --root data/mesh-2wiki --dataset 2wikimultihopqa \
        [--limit 300] [--arms closed_book,passages,vector_only,constellation] [--out report.json]

Five arms, one model, one scorer (SQuAD EM / F1, PHX-1089's):

    closed_book          no material — the prior; 24.8% EM on 2Wiki
    passages             top-k passages by cosine — plain RAG, the published bridge
    vector_only          top-k mesh entities by cosine, as their descriptions
    constellation        the same kind of entities plus the relations among them
    constellation_typed  the same, without the structural descriptors (60% of the list)

Two repairs measured against them, from the losses PHX-1110 found (PHX-1113,
PHX-1114):

    constellation_typed_yn   the typed Constellation with one sentence more in the
                             prompt: a yes/no question is answered yes or no
    constellation_sources    the typed Constellation, then the source paragraphs
                             of its seed-touching entities (passage_k of them)
    constellation_sources_yn both

Two questions about those, measured as arms beside them (PHX-1131, PHX-1132):

    passages_yn / passages_long / passages_long_yn
                             the passages arm with the yes/no sentence the sources
                             arm had, and with as many passages as make it read
                             as much text (--long-passage-k; --sizes-only finds it)
    *_prior                  passages, the typed Constellation or the sources arm
                             with the yes/no sentence, prompted to answer from the
                             model's own knowledge where the material does not hold
                             the answer

One arm for whether accrual's gain is its length (PHX-1134):

    constellation_typed_matched
                             the typed Constellation with its entity list cut or
                             extended, in ranking order, until the material is
                             nearest the length the same question's material has
                             on another build (--length-targets, a file
                             --sizes-only --write-lengths wrote there)

`constellation` against `vector_only` is the graph's own contribution; against
`passages` it is whether the substrate's rendering competes with plain RAG at
all. The founding corpus could not ask either question (PHX-1098: prior 86%).

The run is also read by the dataset's question type and by two pools of the
types — whether the question names its answer (`answer_named`) or not
(`answer_unnamed`): one total over 2Wiki averaged a gain of eleven points on
the questions that do not name their answer against a loss of ten on plain
comparisons (PHX-1127). `scripts/mesh_qa_by_type.py` reads a finished run the
same way.

Costs real money. Prints the model, the tick count and every setting with the
results, because none of it is reproducible without them.

Or none, with a reader outside the project (PHX-1150): --export-jobs writes
every prompt and its hash, a pinned open-weights model answers them on a GPU
(notebooks/phx1150_reader.py), and --answers-from scores those answers against
the prompts built again here, refusing any whose hash differs.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from theogony.agents.factory import build_named_llm
from theogony.agents.spend import run_paid
from theogony.config.settings import Settings
from theogony.mesh.eval.qa_answers import (
    models_that_answered,
    models_that_served,
    summarise_qa_answers,
)
from theogony.mesh.eval.qa_datasets import POOLED_TYPES, load_dataset
from theogony.mesh.eval.qa_mesh import (
    ALL_ARMS,
    BY_TYPE_TABLES,
    DEFAULT_MATCHED_DEPTH,
    DEFAULT_PASSAGE_K,
    MATCHED_ARMS,
    QA_ARMS,
    QA_PAIRS,
    SourceIndex,
    answer_kind,
    answer_qa_set,
    apply_reader_answers,
    base_arm,
    build_qa_jobs,
    by_type_lines,
    by_type_report,
    matched_passage_k,
    material_lengths,
    pair_by_type_lines,
    paired_by_kind,
    paired_qa,
    paragraph_of,
    passage_length_curve,
    prompt_sizes,
    read_jsonl_gz,
    recorded_name_anchors,
    summarise_by_kind,
    unit_rows,
    write_jobs,
)
from theogony.mesh.retrieval.defaults import (
    DEFAULT_K_SEEDS,
    DEFAULT_NAME_ANCHOR_MAX_SPAN,
    DEFAULT_NAME_ANCHOR_RAW_SPANS,
    DEFAULT_NAME_ANCHOR_UNICODE,
    DEFAULT_STABLE_TIES,
    DEFAULT_TOP_K,
)
from theogony.mesh.runtime.oneiros_tick import MeshRuntime
from theogony.mesh.seeds.wikidata5m.embedder import BGESmallEnEmbedder


def _subset(results: list[Any], kind: str) -> list[Any]:
    if kind == "not_yes_no":
        return [r for r in results if answer_kind(r.gold) != "yes_no"]
    return [r for r in results if answer_kind(r.gold) == kind]


def _mean_em(rows: list[Any], arm: str) -> float:
    mine = [r.em for r in rows if r.arm == arm]
    return sum(mine) / len(mine) if mine else float("nan")


def _retrieve_kwargs(args: argparse.Namespace) -> dict[str, Any]:
    """The retrieval options a run passes on, for the answer path and for
    --sizes-only alike. Until PHX-1141 --sizes-only built its own from --seeds
    alone and measured the narrow anchors under the wide anchors' flags."""
    kwargs: dict[str, Any] = {"k_seeds": args.seeds} if args.seeds is not None else {}
    if args.name_anchor_span is not None:
        kwargs["name_anchor_max_span"] = args.name_anchor_span
    if args.name_anchor_unicode is not None:
        kwargs["name_anchor_unicode"] = args.name_anchor_unicode
    if args.name_anchor_raw_spans is not None:
        kwargs["name_anchor_raw_spans"] = args.name_anchor_raw_spans
    if args.stable_ties is not None:
        kwargs["stable_ties"] = args.stable_ties
    return kwargs


def _name_anchors(args: argparse.Namespace) -> dict[str, Any]:
    """The name anchors the run used, not the flags it was given. Until PHX-1147
    an unset flag meant the narrow anchors; since then it means the wide ones."""
    return {
        "name_anchor_span": (
            DEFAULT_NAME_ANCHOR_MAX_SPAN
            if args.name_anchor_span is None
            else int(args.name_anchor_span)
        ),
        "name_anchor_unicode": (
            DEFAULT_NAME_ANCHOR_UNICODE
            if args.name_anchor_unicode is None
            else bool(args.name_anchor_unicode)
        ),
        "name_anchor_raw_spans": (
            DEFAULT_NAME_ANCHOR_RAW_SPANS
            if args.name_anchor_raw_spans is None
            else bool(args.name_anchor_raw_spans)
        ),
    }


def _stable_ties(args: argparse.Namespace) -> bool:
    """The tie order the run used, not the flag it was given."""
    return DEFAULT_STABLE_TIES if args.stable_ties is None else bool(args.stable_ties)


def _jobs(
    args: argparse.Namespace,
    runtime: MeshRuntime,
    embed: Any,
    questions: list[Any],
    passages: list[Any],
    passage_vectors: np.ndarray | None,
    arms: tuple[str, ...],
    targets: dict[str, int] | None,
) -> list[Any]:
    """Every prompt of the run, built as `answer_qa_set` builds them, and none
    sent: what --sizes-only measures, --export-jobs hands a reader outside the
    project and --answers-from scores that reader's answers against (PHX-1150)."""
    runtime.rebuild_csr()
    retrieve_kwargs = _retrieve_kwargs(args)
    source_index = (
        SourceIndex.from_runtime(runtime)
        if any(base_arm(a) == "constellation_sources" for a in arms)
        else None
    )
    return build_qa_jobs(
        runtime,
        embed,
        questions,
        passages,
        passage_vectors,
        arms=arms,
        top_k=args.top_k,
        passage_k=args.passage_k,
        long_passage_k=args.long_passage_k,
        source_index=source_index,
        length_targets=targets,
        matched_depth=args.matched_depth,
        **retrieve_kwargs,
    )


def _run_settings(
    args: argparse.Namespace, runtime: MeshRuntime, questions: list[Any], arms: tuple[str, ...]
) -> dict[str, Any]:
    """What a file of prompts was built with, in the run file's own keys."""
    return {
        "mesh": str(args.root),
        "ticks": runtime.tick_count(),
        "dataset": args.dataset,
        "questions": len(questions),
        "seed": args.seed,
        "arms": list(arms),
        "top_k": args.top_k,
        "passage_k": args.passage_k,
        "long_passage_k": args.long_passage_k,
        "k_seeds": args.seeds if args.seeds is not None else DEFAULT_K_SEEDS,
        **_name_anchors(args),
        "stable_ties": _stable_ties(args),
    }


def _sizes_only(
    args: argparse.Namespace,
    runtime: MeshRuntime,
    embed: Any,
    questions: list[Any],
    passages: list[Any],
    passage_vectors: np.ndarray | None,
    arms: tuple[str, ...],
    targets: dict[str, int] | None,
) -> None:
    """The prompts of a run, built and measured, and no call made: what each
    arm reads, how often its material holds the answer, and the passage budget
    whose prompts read as much as the sources arm's (PHX-1131)."""
    t = time.perf_counter()
    jobs = _jobs(args, runtime, embed, questions, passages, passage_vectors, arms, targets)
    sizes = prompt_sizes(jobs)
    print(f"{len(jobs)} prompts built in {time.perf_counter() - t:.0f} s, none sent")
    print(f"\n{'arm':32s} {'mean chars':>11s} {'median':>8s} {'max':>7s} {'gold in ctx':>12s}")
    for arm in arms:
        row = sizes[arm]
        print(
            f"{arm:32s} {row['mean_chars']:11.0f} {row['median_chars']:8.0f} "
            f"{row['max_chars']:7.0f} {row['gold_in_context']:12.1%}"
        )
    lengths = material_lengths(jobs)
    matched = _matched_report(jobs, targets) if targets is not None else {}
    for arm, row in matched.items():
        print(
            f"\n{arm}: material {row['mean_material_chars']:.0f} chars against a mean target of "
            f"{row['mean_target_chars']:.0f} (mean gap {row['mean_abs_gap_chars']:.0f}, "
            f"{row['short_of_target']:.0f} questions more than 10% short); "
            f"{row['mean_entities_shown']:.1f} entities on average"
        )
    report: dict[str, Any] = {
        "mesh": str(args.root),
        "dataset": args.dataset,
        "questions": len(questions),
        "seed": args.seed,
        "top_k": args.top_k,
        "passage_k": args.passage_k,
        "long_passage_k": args.long_passage_k,
        "k_seeds": args.seeds if args.seeds is not None else DEFAULT_K_SEEDS,
        **_name_anchors(args),
        "stable_ties": _stable_ties(args),
        "arms": sizes,
    }
    if matched:
        report["matched_arm"] = matched
        report["length_targets"] = str(args.length_targets)
        report["matched_depth"] = args.matched_depth
    target_arm = next((a for a in arms if base_arm(a) == "constellation_sources"), None)
    if passage_vectors is not None and target_arm is not None:
        curve = passage_length_curve(
            passage_vectors,
            [embed(q.question) for q in questions],
            questions,
            passages,
            max_k=args.curve_max_k,
        )
        target = sizes[target_arm]["mean_chars"]
        k = matched_passage_k(curve, target)
        print(f"\npassages by budget k (mean chars, gold in ctx); {target_arm} reads {target:.0f}")
        for row in curve:
            mark = "  <- matched" if int(row["k"]) == k else ""
            print(
                f"  k={int(row['k']):3d} {row['mean_chars']:8.0f} "
                f"{row['gold_in_context']:7.1%}{mark}"
            )
        if k is None:
            print(f"no budget up to k={args.curve_max_k} reads as much; raise --curve-max-k")
        report["passage_curve"] = curve
        report["matched"] = {"arm": target_arm, "mean_chars": target, "long_passage_k": k}
    if args.write_lengths:
        args.write_lengths.parent.mkdir(parents=True, exist_ok=True)
        args.write_lengths.write_text(
            json.dumps(
                {
                    "mesh": str(args.root),
                    "dataset": args.dataset,
                    "questions": len(questions),
                    "seed": args.seed,
                    "top_k": args.top_k,
                    **_name_anchors(args),
                    "material_chars": lengths,
                },
                indent=1,
            ),
            encoding="utf-8",
        )
        print(f"lengths written: {args.write_lengths}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"written: {args.out}")


def _matched_report(jobs: list[Any], targets: dict[str, int]) -> dict[str, dict[str, float]]:
    """How near the matched arm came to its targets (PHX-1134)."""
    out: dict[str, dict[str, float]] = {}
    for arm in MATCHED_ARMS:
        mine = [j.result for j in jobs if j.result.arm == arm]
        if not mine:
            continue
        gaps = [(r.material_chars or 0) - targets[r.qid] for r in mine]
        out[arm] = {
            "mean_material_chars": float(np.mean([r.material_chars or 0 for r in mine])),
            "mean_target_chars": float(np.mean([targets[r.qid] for r in mine])),
            "mean_abs_gap_chars": float(np.mean([abs(g) for g in gaps])),
            "short_of_target": float(
                sum(1 for r, g in zip(mine, gaps, strict=True) if g < -0.1 * targets[r.qid])
            ),
            "mean_entities_shown": float(np.mean([r.entities_shown or 0 for r in mine])),
        }
    return out


def _load_targets(args: argparse.Namespace) -> dict[str, int] | None:
    """The matched arm's per-question targets, from a lengths file another
    build's --sizes-only --write-lengths wrote; checked against this run's
    question set."""
    if args.length_targets is None:
        return None
    data = json.loads(args.length_targets.read_text(encoding="utf-8"))
    for key in ("dataset", "seed", "top_k"):
        if data.get(key) != getattr(args, key):
            raise SystemExit(
                f"{args.length_targets}: {key} is {data.get(key)!r}, this run's is "
                f"{getattr(args, key)!r}"
            )
    # A lengths file written before PHX-1147 does not say which anchors made its
    # material; those files were written with the narrow ones.
    theirs = recorded_name_anchors(data)
    if theirs != _name_anchors(args):
        raise SystemExit(
            f"{args.length_targets}: its material was retrieved with the name anchors "
            f"{theirs}, this run's are {_name_anchors(args)}"
        )
    by_arm = data["material_chars"]
    if args.length_arm not in by_arm:
        raise SystemExit(f"{args.length_targets} holds no lengths for {args.length_arm!r}")
    return {str(qid): int(chars) for qid, chars in by_arm[args.length_arm].items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--dataset", default="2wikimultihopqa")
    ap.add_argument("--cache-dir", default=Path("data/raw/qa_bench"), type=Path)
    ap.add_argument("--max-questions", type=int, default=1000, help="the sampled question set")
    ap.add_argument("--seed", type=int, default=0, help="sampling seed, as in mesh_qa_answers.py")
    ap.add_argument(
        "--limit", type=int, default=0, help="first N of the sampled questions (0 = all)"
    )
    ap.add_argument("--arms", default=",".join(QA_ARMS), help=f"any of {','.join(ALL_ARMS)}")
    ap.add_argument("--top-k", type=int, default=DEFAULT_TOP_K, help="entities for the mesh arms")
    ap.add_argument("--passage-k", type=int, default=DEFAULT_PASSAGE_K)
    ap.add_argument(
        "--long-passage-k",
        type=int,
        default=None,
        help="passages for the passages_long arms (PHX-1131)",
    )
    ap.add_argument(
        "--sizes-only",
        action="store_true",
        help="no model: count each arm's prompt length and answer ceiling, and the passage "
        "budget that reads as much as the sources arm (PHX-1131)",
    )
    ap.add_argument(
        "--curve-max-k", type=int, default=40, help="passage budgets --sizes-only tries"
    )
    ap.add_argument(
        "--write-lengths",
        type=Path,
        help="with --sizes-only: write each question's material length per arm, the "
        "targets of a matched arm on another build (PHX-1134)",
    )
    ap.add_argument(
        "--length-targets",
        type=Path,
        help="a --write-lengths file from another build: the matched arm's targets",
    )
    ap.add_argument(
        "--length-arm",
        default="constellation_typed",
        help="whose lengths in --length-targets the matched arm is held to",
    )
    ap.add_argument(
        "--matched-depth",
        type=int,
        default=DEFAULT_MATCHED_DEPTH,
        help="entities retrieved when a target is longer than the material at --top-k",
    )
    ap.add_argument("--seeds", type=int, default=None, help="k_seeds for the constellation arm")
    ap.add_argument(
        "--name-anchor-span",
        type=int,
        default=None,
        help="longest capitalised span looked up as a name (default: the library's, 14 "
        "since PHX-1147; the narrow anchors are 3; PHX-1142)",
    )
    ap.add_argument(
        "--name-anchor-unicode",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="read name-anchor words in any script, or only A-Z (--no-name-anchor-unicode); "
        "default: the library's, any script since PHX-1147 (PHX-1142)",
    )
    ap.add_argument(
        "--name-anchor-raw-spans",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="look name-anchor spans up as the question wrote them, so the label index "
        "folds their punctuation as it folded the labels', or join the tokens "
        "(--no-name-anchor-raw-spans); default: the library's, raw since PHX-1147 "
        "(PHX-1145)",
    )
    ap.add_argument(
        "--stable-ties",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="order entities of equal activation by CSR position, or not "
        "(--no-stable-ties: torch.topk's order); default: the library's (PHX-1141)",
    )
    ap.add_argument(
        "--export-jobs",
        type=Path,
        help="no model: write every prompt with its hash, and none of the answer key, as "
        "gzipped JSON lines for a reader outside the project (PHX-1150)",
    )
    ap.add_argument(
        "--answers-from",
        type=Path,
        help="no model: score the answers a reader outside the project gave to this run's "
        "prompts, a file of notebooks/phx1150_reader.py; refused unless every prompt's hash "
        "matches (PHX-1150)",
    )
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument(
        "--spend-limit-usd",
        type=float,
        default=None,
        help="the most this run may spend; default THEOGONY_LLM__SPEND_LIMIT_USD or 5 (PHX-1124)",
    )
    ap.add_argument("--passage-vectors", type=Path, help="default: <root>/passage_vectors.npy")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    if args.curve_max_k < 1:
        ap.error("--curve-max-k must be at least 1")
    if args.write_lengths and not args.sizes_only:
        ap.error("--write-lengths needs --sizes-only")
    if sum(bool(x) for x in (args.sizes_only, args.export_jobs, args.answers_from)) > 1:
        ap.error("--sizes-only, --export-jobs and --answers-from exclude each other")

    settings = Settings()
    arms = tuple(a.strip() for a in args.arms.split(",") if a.strip())
    data = load_dataset(
        args.dataset, args.cache_dir, max_questions=args.max_questions, seed=args.seed
    )
    questions = data.questions[: args.limit] if args.limit else data.questions
    targets = _load_targets(args)
    runtime = MeshRuntime.open(args.root)
    embedder = BGESmallEnEmbedder()

    vectors_path = args.passage_vectors or (args.root / "passage_vectors.npy")
    # The passages arms read them, and --sizes-only measures a passage budget
    # against the sources arm.
    if any(base_arm(a) in ("passages", "passages_long") for a in arms) or args.sizes_only:
        if vectors_path.exists():
            passage_vectors = np.load(vectors_path)
        else:
            t = time.perf_counter()
            texts = [paragraph_of(p) for p in data.passages]
            rows = asyncio.run(embedder.embed_many(texts, batch_size=64))
            passage_vectors = unit_rows(np.asarray(rows, dtype=np.float32))
            np.save(vectors_path, passage_vectors)
            print(
                f"embedded {len(texts)} passages in {time.perf_counter() - t:.0f} s "
                f"-> {vectors_path}"
            )
    else:
        passage_vectors = None

    # Embedded up front, in one batch: the answer loop runs inside an event loop
    # of its own, and an `asyncio.run` inside it is an error, not a slowdown.
    texts = [q.question for q in questions]
    cache = dict(zip(texts, asyncio.run(embedder.embed_many(texts, batch_size=64)), strict=True))

    def embed(text: str) -> list[float]:
        return cache[text]

    if args.sizes_only:
        _sizes_only(args, runtime, embed, questions, data.passages, passage_vectors, arms, targets)
        return

    if args.export_jobs:
        t = time.perf_counter()
        jobs = _jobs(args, runtime, embed, questions, data.passages, passage_vectors, arms, targets)
        digest = write_jobs(args.export_jobs, _run_settings(args, runtime, questions, arms), jobs)
        print(
            f"{len(jobs)} prompts built in {time.perf_counter() - t:.0f} s, none sent: "
            f"{args.export_jobs} sha256 {digest}"
        )
        return

    k_seeds = args.seeds if args.seeds is not None else DEFAULT_K_SEEDS
    settings_line = (
        f"mesh={args.root} ticks={runtime.tick_count()} questions={len(questions)} "
        f"arms={','.join(arms)} top_k={args.top_k} passage_k={args.passage_k} "
        f"long_passage_k={args.long_passage_k} k_seeds={k_seeds} "
        f"stable_ties={_stable_ties(args)} "
        + " ".join(f"{k}={v}" for k, v in _name_anchors(args).items())
    )
    llm: Any = None
    reader: dict[str, Any] | None = None
    t = time.perf_counter()
    if args.answers_from:
        # A reader outside the project answered the prompts --export-jobs wrote
        # (PHX-1150); they are built again here, and an answer whose prompt hash
        # is not the rebuilt prompt's is refused rather than scored.
        header, answer_rows = read_jsonl_gz(args.answers_from)
        jobs = _jobs(args, runtime, embed, questions, data.passages, passage_vectors, arms, targets)
        try:
            results = apply_reader_answers(jobs, header, answer_rows)
        except ValueError as exc:
            raise SystemExit(f"{args.answers_from}: {exc}") from exc
        reader = {k: v for k, v in header.items() if k != "kind"}
        # which answers were scored, so two files of one pass are told apart
        reader["answers_file"] = str(args.answers_from)
        reader["answers_sha256"] = hashlib.sha256(args.answers_from.read_bytes()).hexdigest()
        named = str(header["model"])
        model_label = f"{header.get('engine') or 'reader'}/{named}"
        print(f"model={model_label} {settings_line} -> answers from {args.answers_from}, no call")
    else:
        # A measurement answers with the model it names or not at all: the
        # project's default fallback (another provider when the primary call
        # fails) once answered about half of four runs with claude-sonnet-4-6
        # while their headers said deepseek-chat, after the DeepSeek balance ran
        # out (PHX-1123). A failed call scores as an empty answer, which the
        # summary counts.
        llm = build_named_llm(settings, spend_limit_usd=args.spend_limit_usd)
        named = settings.llm.model_id
        model_label = f"{settings.llm.provider}/{settings.llm.model_id or 'default'}"
        retrieve_kwargs = _retrieve_kwargs(args)
        print(
            f"model={settings.llm.provider}/{settings.llm.model_id or '<default>'} "
            f"{settings_line} -> {len(questions) * len(arms)} calls"
        )
        # One event loop for the preflight and the run; a stop ends the run with
        # its reason (PHX-1124).
        results = run_paid(
            llm,
            lambda: answer_qa_set(
                runtime,
                embed,
                llm,
                questions,
                data.passages,
                passage_vectors,
                arms=arms,
                top_k=args.top_k,
                passage_k=args.passage_k,
                long_passage_k=args.long_passage_k,
                concurrency=args.concurrency,
                length_targets=targets,
                matched_depth=args.matched_depth,
                **retrieve_kwargs,
            ),
        )
    elapsed = time.perf_counter() - t
    summary = summarise_qa_answers(results)
    answered = models_that_answered(results)
    served = models_that_served(results)
    print(f"answered by: {answered}  served by (as the responses name it): {served}")
    if any(model not in (named, "none") for model in answered):
        print(f"WARNING: answers from a model other than {named!r}: {answered}")
    if answered.get("none"):
        print(f"WARNING: {answered['none']} calls failed and score as empty answers")

    print(f"\n{'arm':14s} {'EM':>7s} {'F1':>7s} {'gold in ctx':>12s} {'empty':>6s}")
    for arm in arms:
        s = summary[arm]
        print(
            f"{arm:14s} {s['exact_match']:7.1%} {s['f1']:7.1%} "
            f"{s['gold_in_context']:12.1%} {s['empty_answers']:6.0f}"
        )

    by_kind = summarise_by_kind(results)
    for metric, label in (
        ("exact_match", "exact match by answer kind"),
        ("f1", "F1 by answer kind"),
        ("gold_in_context", "answer in material, by kind"),
    ):
        print(f"\n{label:28s} " + " ".join(f"{a[:12]:>12s}" for a in arms))
        for kind in ("entity", "yes_no", "date"):
            if kind in by_kind:
                n = int(next(iter(by_kind[kind].values()))["questions"])
                cells = " ".join(
                    f"{by_kind[kind].get(a, {}).get(metric, float('nan')):12.1%}" for a in arms
                )
                print(f"{kind + f' (n={n})':28s} {cells}")

    # By what the question asks for, not only by what the answer looks like
    # (PHX-1127). Empty tables when the dataset labels no types.
    typed = by_type_report(results, pooled=POOLED_TYPES.get(args.dataset))
    if typed["by_type"]:
        for metric, label in BY_TYPE_TABLES:
            print(f"\n{label}")
            print("\n".join(by_type_lines(typed["by_type"], arms, metric=metric)))

    paired: dict[str, dict[str, float]] = {}
    paired_by_kind_tables: dict[str, dict[str, dict[str, float]]] = {}
    for arm, base in QA_PAIRS:
        if arm in summary and base in summary:
            p = paired_qa(results, arm=arm, baseline=base)
            paired[f"{arm}_vs_{base}"] = p
            d_em = summary[arm]["exact_match"] - summary[base]["exact_match"]
            d_f1 = summary[arm]["f1"] - summary[base]["f1"]
            print(
                f"\n{arm} vs {base}: EM {d_em:+.1%}  F1 {d_f1:+.1%}   "
                f"EM better/worse/equal {p['em_better']:.0f}/{p['em_worse']:.0f}"
                f"/{p['em_equal']:.0f} "
                f"(p={p['p_em']:.3g})   F1 better/worse {p['f1_better']:.0f}/{p['f1_worse']:.0f} "
                f"(p={p['p_f1']:.3g})"
            )
            # The repairs' finish lines are read by kind (PHX-1113: the yes/no
            # questions and what the variant costs on the rest).
            if arm not in QA_ARMS:
                by_kind_pairs = paired_by_kind(results, arm=arm, baseline=base)
                paired_by_kind_tables[f"{arm}_vs_{base}"] = by_kind_pairs
                for kind, pk in by_kind_pairs.items():
                    sub = _subset(results, kind)
                    em_a = _mean_em(sub, arm)
                    em_b = _mean_em(sub, base)
                    print(
                        f"    {kind:11s} n={pk['questions']:.0f}  EM {em_a - em_b:+.1%}  "
                        f"better/worse {pk['em_better']:.0f}/{pk['em_worse']:.0f} "
                        f"(p={pk['p_em']:.3g})"
                    )
            key = f"{arm}_vs_{base}"
            if key in typed["paired_by_type"]:
                print(
                    "\n".join(
                        pair_by_type_lines(
                            typed["paired_by_type"][key], typed["paired_in_pool"][key]
                        )
                    )
                )
    print(f"\n{elapsed / 60:.1f} min")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(
                {
                    "model": model_label,
                    "mesh": str(args.root),
                    "ticks": runtime.tick_count(),
                    "dataset": args.dataset,
                    "questions": len(questions),
                    "top_k": args.top_k,
                    "passage_k": args.passage_k,
                    "long_passage_k": args.long_passage_k,
                    "length_targets": str(args.length_targets) if targets else None,
                    "length_arm": args.length_arm if targets else None,
                    "matched_depth": args.matched_depth if targets else None,
                    "k_seeds": k_seeds,
                    **_name_anchors(args),
                    "stable_ties": _stable_ties(args),
                    "seed": args.seed,
                    # who actually answered, per model (PHX-1123)
                    "answered_by": answered,
                    # what each response says served it, behind the name (PHX-1125)
                    "served_by_answer": served,
                    # what it cost, and the model the provider says served the name (PHX-1124)
                    "spent_usd": round(llm.spent_usd, 4) if llm is not None else 0.0,
                    "spend_limit_usd": llm.limit_usd if llm is not None else None,
                    "served_by": (
                        (llm.preflight.served_model_id if llm.preflight else "")
                        if llm is not None
                        else ",".join(sorted(served))
                    ),
                    # the reader outside the project, its engine, revision and
                    # hardware; None for a run that called a provider (PHX-1150)
                    "reader": reader,
                    "summary": summary,
                    "by_kind": by_kind,
                    "paired": paired,
                    "paired_by_kind": paired_by_kind_tables,
                    # by_type, paired_by_type, paired_in_pool (PHX-1127)
                    **typed,
                    "answers": [
                        {
                            "qid": r.qid,
                            "arm": r.arm,
                            "question_type": r.question_type,
                            "question": r.question,
                            "gold": r.gold,
                            "answer": r.answer,
                            "em": r.em,
                            "f1": r.f1,
                            "gold_in_context": r.gold_in_context,
                            "attached_passages": r.attached_passages,
                            "model": r.model,
                            "served_model": r.served_model,
                            "material_chars": r.material_chars,
                            "entities_shown": r.entities_shown,
                            "prompt_sha256": r.prompt_sha256,
                        }
                        for r in results
                    ],
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        print(f"written: {args.out}")


if __name__ == "__main__":
    main()
