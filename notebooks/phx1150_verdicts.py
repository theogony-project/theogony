#!/usr/bin/env python
"""PHX-1150's verdicts, by the rules committed in phoenix-backlog/PHX-1150.yaml.

    python notebooks/phx1150_verdicts.py [--runs data/run_reports/qa_constellation] \
        [--json data/run_reports/phx1150/verdicts.json] [--no-deepseek]

Reads, per dataset (tag `2wiki` or `hotpotqa`), the run files
scripts/mesh_qa_constellation.py wrote for the three passes:

    {tag}_1000_phx1150_open_A.json    the open reader (--answers-from), file order
    {tag}_1000_phx1150_open_B.json    the open reader again, fresh process, shuffled
    {tag}_1000_phx1150_deepseek.json  deepseek-chat on the same prompts

Before anything is judged, every run is checked to be the registered one: the
open reader's file, model, revision, precision, order seed and prompt file, that it
answered every prompt, and the model D
names. Every pair is checked to have asked the same prompts, by the hash each
row carries. A run or pair that fails a check is refused, not judged. A missing
D is refused too, unless --no-deepseek says it was not run; R3 is then not
measured.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from theogony.mesh.eval.qa_answers import QAAnswerResult
from theogony.mesh.eval.qa_datasets import POOLED_TYPES
from theogony.mesh.eval.qa_mesh import paired_by_found, paired_qa, results_from_run

DATASETS = {"2wiki": "2wikimultihopqa", "hotpotqa": "hotpotqa"}
ARMS = ("closed_book", "passages", "vector_only", "constellation_typed")
TYPED = "constellation_typed"
# The registered reader and prompt files (PHX-1150.yaml).
MODEL = "Qwen/Qwen2.5-3B-Instruct"
REVISION = "aa8e72537993ba99e69dfaafa59ed015b17504d1"
DTYPE = "float16"
# notebooks/phx1150_reader.py, as registered
READER_SHA256 = "9792f16d7fe23ea90dc9df4666f92976b0a582e8e24054564d2402a7e0d9cc32"
ORDER_SEEDS = {"A": None, "B": 1150}
JOBS_SHA256 = {
    "2wikimultihopqa": "3d4062dec99a6418608683504920ee136490a866fcc0a701d79a8ad2bc59b88b",
    "hotpotqa": "fdc640e23c6c376b870bc8149c6e631a5a6310e07bf4236a891e506609e49dce",
}
DEEPSEEK = "deepseek/deepseek-chat"
# Pass D's run files, committed before A or B was scored (PHX-1150.yaml).
DEEPSEEK_RUN_SHA256 = {
    "2wiki": "90ad08d6804b3d1eb8ed393d8a091a8fb5892117ee40be8f45730a68f5dc23ed",
    "hotpotqa": "ef8834a7f0c3a0ff5a98a2f9d95dfa33a00f0c409c3ca49a71617b671b4aef38",
}
# The registered bounds.
R1_MOST_MOVED = 5  # questions per arm whose exact match may differ between A and B
R2_P = 0.01
R3_P = 0.05
R4_P = 0.05
R4_LEAST_DISCORDANT = 20  # fewer, and "not told apart" says nothing

Run = tuple[dict[str, Any], list[QAAnswerResult]]


def _load(path: Path) -> Run | None:
    if not path.exists():
        return None
    run = json.loads(path.read_text(encoding="utf-8"))
    return run, results_from_run(run)


def check_open_pass(name: str, run: dict[str, Any], dataset: str, label: str) -> None:
    """Refuse an open-reader run that is not the registered pass."""
    reader = run.get("reader") or {}
    want = {
        "model": MODEL,
        "revision": REVISION,
        "order_seed": ORDER_SEEDS[label],
        "jobs_sha256": JOBS_SHA256[dataset],
        "reader_sha256": READER_SHA256,
        "dtype": DTYPE,
        "limit": None,
    }
    got = {key: reader.get(key) for key in want}
    if got != want:
        sys.exit(f"{name}: not the registered pass {label}: {got} against {want}")
    others = {m: n for m, n in (run.get("answered_by") or {}).items() if m != MODEL}
    if others:
        sys.exit(f"{name}: answered by {others}, not only by {MODEL}")


def check_deepseek(name: str, run: dict[str, Any]) -> int:
    """Refuse a D run that names another model or was answered by one; return
    how many of its calls failed (R3 is undecided on that dataset if any did)."""
    if run.get("model") != DEEPSEEK:
        sys.exit(f"{name}: names {run.get('model')!r}, not {DEEPSEEK!r}")
    answered = run.get("answered_by") or {}
    others = {m: n for m, n in answered.items() if m not in ("deepseek-chat", "none")}
    if others:
        sys.exit(f"{name}: answered by {others}, not by deepseek-chat")
    served = {m for m in (run.get("served_by_answer") or {}) if m != "none"}
    if len(served) > 1:
        sys.exit(f"{name}: served by {sorted(served)}, more than one model behind the name")
    return int(answered.get("none", 0))


def _hashes(results: list[QAAnswerResult]) -> dict[tuple[str, str], str | None]:
    return {(r.qid, r.arm): r.prompt_sha256 for r in results if r.arm in ARMS}


def same_prompts(name: str, x: list[QAAnswerResult], y: list[QAAnswerResult]) -> None:
    hx, hy = _hashes(x), _hashes(y)
    if set(hx) != set(hy) or len(hx) != len(ARMS) * len({r.qid for r in x}):
        sys.exit(f"{name}: the two runs did not ask the same questions on the four arms")
    missing = [k for k, v in hx.items() if v is None or hy[k] is None]
    if missing:
        sys.exit(f"{name}: {len(missing)} rows carry no prompt hash (written before PHX-1150)")
    other = [k for k in hx if hx[k] != hy[k]]
    if other:
        sys.exit(f"{name}: {len(other)} prompts differ between the two runs, e.g. {other[0]}")


def _em(results: list[QAAnswerResult], arm: str) -> float:
    rows = [r.em for r in results if r.arm == arm]
    return sum(rows) / len(rows)


def _conditions(run: dict[str, Any]) -> list[str]:
    """Every GPU and library set that answered a pass, as the reader recorded them."""
    reader = run.get("reader") or {}
    envs = reader.get("envs")
    return sorted(envs) if envs else [str(reader.get("gpu"))]


def r1(a: Run, b: Run) -> dict[str, Any]:
    (run_a, rows_a), (run_b, rows_b) = a, b
    conditions = [_conditions(run_a), _conditions(run_b)]
    by_b = {(r.qid, r.arm): r for r in rows_b}
    moved: dict[str, int] = {}
    same_text = 0
    for r in rows_a:
        other = by_b[(r.qid, r.arm)]
        moved[r.arm] = moved.get(r.arm, 0) + int(r.em != other.em)
        same_text += int(r.answer == other.answer)
    one_condition = len(conditions[0]) == 1 and conditions[0] == conditions[1]
    if not one_condition:
        verdict = "undecided"
    else:
        verdict = "met" if max(moved.values()) <= R1_MOST_MOVED else "contradicted"
    return {
        "verdict": verdict,
        "conditions": conditions,
        "em_moved_by_arm": moved,
        "same_answer_text": same_text,
        "answers": len(rows_a),
    }


def r2(rows: list[QAAnswerResult]) -> dict[str, Any]:
    p = paired_qa(rows, arm=TYPED, baseline="closed_book")
    diff = _em(rows, TYPED) - _em(rows, "closed_book")
    met = diff > 0 and p["p_em"] < R2_P
    return {
        "verdict": "met" if met else "contradicted",
        "em_typed": _em(rows, TYPED),
        "em_closed_book": _em(rows, "closed_book"),
        "better": p["em_better"],
        "worse": p["em_worse"],
        "p": p["p_em"],
    }


def _sign(x: float) -> int:
    return (x > 0) - (x < 0)


def r3(
    open_rows: list[QAAnswerResult], ds_rows: list[QAAnswerResult] | None, failed: int = 0
) -> dict[str, Any]:
    """Per comparison: met when both readers' differences have one sign, neither
    zero, and at least one has p < R3_P; contradicted when the signs are opposite
    and both have p < R3_P; undecided otherwise, an exact zero included, and on
    a dataset where any call of D failed."""
    out: dict[str, Any] = {}
    for base in ("passages", "vector_only"):
        key = f"{TYPED}_vs_{base}"
        if ds_rows is None:
            out[key] = {"verdict": "not measured (no DeepSeek pass)"}
            continue
        cells = {}
        for reader, rows in (("open", open_rows), ("deepseek", ds_rows)):
            p = paired_qa(rows, arm=TYPED, baseline=base)
            cells[reader] = {
                "em_diff": _em(rows, TYPED) - _em(rows, base),
                "better": p["em_better"],
                "worse": p["em_worse"],
                "p": p["p_em"],
            }
        signs = [_sign(cells[r]["em_diff"]) for r in ("open", "deepseek")]
        significant = [cells[r]["p"] < R3_P for r in ("open", "deepseek")]
        if failed:
            verdict = f"undecided ({failed} calls of D failed)"
        elif 0 not in signs and signs[0] == signs[1] and any(significant):
            verdict = "met"
        elif 0 not in signs and signs[0] != signs[1] and all(significant):
            verdict = "contradicted"
        else:
            verdict = "undecided"
        out[key] = {"verdict": verdict, **cells}
    return out


def _unnamed_both(rows: list[QAAnswerResult], dataset: str) -> dict[str, float] | None:
    pool = POOLED_TYPES[dataset]["answer_unnamed"]
    subset = [r for r in rows if r.question_type in pool]
    return paired_by_found(subset, arm=TYPED, baseline="passages").get("both")


def r4(
    rows: list[QAAnswerResult], dataset: str, ds_rows: list[QAAnswerResult] | None
) -> dict[str, Any]:
    """On the questions that do not name their answer, where both materials hold
    the gold: not told apart (p >= R4_P) is met, p < R4_P contradicted, fewer
    than R4_LEAST_DISCORDANT discordant questions undecided. D's same cell is
    reported beside it, not judged."""
    both = _unnamed_both(rows, dataset)
    deepseek = _unnamed_both(ds_rows, dataset) if ds_rows is not None else None
    if both is None:
        return {"verdict": "undecided", "reason": "no such question", "deepseek": deepseek}
    discordant = both["em_better"] + both["em_worse"]
    if discordant < R4_LEAST_DISCORDANT:
        verdict = "undecided"
    else:
        verdict = "met" if both["p_em"] >= R4_P else "contradicted"
    return {
        "verdict": verdict,
        "questions": both["questions"],
        "typed_better": both["em_better"],
        "passages_better": both["em_worse"],
        "p": both["p_em"],
        "deepseek": deepseek,
    }


def judge(tag: str, dataset: str, a: Run, b: Run, d: Run | None) -> dict[str, Any]:
    check_open_pass(f"{tag} A", a[0], dataset, "A")
    check_open_pass(f"{tag} B", b[0], dataset, "B")
    same_prompts(f"{tag} A/B", a[1], b[1])
    failed = 0
    if d is not None:
        failed = check_deepseek(f"{tag} D", d[0])
        same_prompts(f"{tag} A/D", a[1], d[1])
    readers = [("open_A", a[1]), ("open_B", b[1])] + ([("deepseek", d[1])] if d else [])
    return {
        "R1": r1(a, b),
        "R2": r2(a[1]),
        "R3": r3(a[1], d[1] if d is not None else None, failed),
        "R4": r4(a[1], dataset, d[1] if d is not None else None),
        "deepseek_failed_calls": failed,
        "em_by_arm": {name: {arm: _em(rows, arm) for arm in ARMS} for name, rows in readers},
        "gold_in_context": {
            arm: sum(r.gold_in_context for r in a[1] if r.arm == arm)
            / sum(1 for r in a[1] if r.arm == arm)
            for arm in ARMS
        },
    }


def _print(report: dict[str, Any]) -> None:
    for dataset, rows in report.items():
        print(f"\n{dataset}")
        for reader, ems in rows["em_by_arm"].items():
            print(f"  EM {reader:9s} " + "  ".join(f"{arm} {em:.1%}" for arm, em in ems.items()))
        r = rows["R1"]
        print(
            f"  (R1) {r['verdict']}: EM moved by arm {r['em_moved_by_arm']}; "
            f"{r['same_answer_text']}/{r['answers']} answers identical; {r['conditions']}"
        )
        r = rows["R2"]
        print(
            f"  (R2) {r['verdict']}: typed {r['em_typed']:.1%} vs closed book "
            f"{r['em_closed_book']:.1%}, {r['better']:.0f}/{r['worse']:.0f}, p={r['p']:.2g}"
        )
        for key, cell in rows["R3"].items():
            if "open" not in cell:
                print(f"  (R3) {key}: {cell['verdict']}")
                continue
            o, s = cell["open"], cell["deepseek"]
            print(
                f"  (R3) {key}: {cell['verdict']}; open {o['em_diff']:+.1%} "
                f"({o['better']:.0f}/{o['worse']:.0f}, p={o['p']:.2g}), deepseek "
                f"{s['em_diff']:+.1%} ({s['better']:.0f}/{s['worse']:.0f}, p={s['p']:.2g})"
            )
        r = rows["R4"]
        if "p" in r:
            ds = r["deepseek"]
            beside = (
                f"; deepseek {ds['em_better']:.0f}/{ds['em_worse']:.0f}, p={ds['p_em']:.2g}"
                if ds
                else ""
            )
            print(
                f"  (R4) {r['verdict']}: answer not named, both hold the gold "
                f"({r['questions']:.0f}): typed/passages better "
                f"{r['typed_better']:.0f}/{r['passages_better']:.0f}, p={r['p']:.2g}{beside}"
            )
        else:
            print(f"  (R4) {r['verdict']}: {r['reason']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=Path, default=Path("data/run_reports/qa_constellation"))
    ap.add_argument("--json", type=Path)
    ap.add_argument(
        "--no-deepseek", action="store_true", help="D was not run: judge without it (R3 unmeasured)"
    )
    args = ap.parse_args()
    report: dict[str, Any] = {}
    for tag, dataset in DATASETS.items():
        a = _load(args.runs / f"{tag}_1000_phx1150_open_A.json")
        b = _load(args.runs / f"{tag}_1000_phx1150_open_B.json")
        d_path = args.runs / f"{tag}_1000_phx1150_deepseek.json"
        d = _load(d_path)
        if d is not None:
            got = hashlib.sha256(d_path.read_bytes()).hexdigest()
            if got != DEEPSEEK_RUN_SHA256[tag]:
                sys.exit(f"{d_path}: sha256 {got} is not the committed pass D's")
        if a is None or b is None:
            sys.exit(f"{tag}: pass A or B of the open reader is missing under {args.runs}")
        if d is None and not args.no_deepseek:
            sys.exit(f"{tag}: pass D is missing under {args.runs}; --no-deepseek if it was not run")
        report[dataset] = judge(tag, dataset, a, b, d)
    _print(report)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nwritten: {args.json}")


if __name__ == "__main__":
    main()
