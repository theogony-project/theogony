#!/usr/bin/env python
"""PHX-1144 verdicts, standard library only, written before the sitting.

    python notebooks/phx1144_verdicts.py <runs dir> [--json verdicts.json]

Reads ``<dataset>_fresh_phx1144_<setting>.json`` for the settings n, w6 and r14
on 2wikimultihopqa and hotpotqa, as notebooks/phx1144_fresh_questions.ipynb
writes them, and applies the eight expectations of phoenix-backlog/PHX-1144.yaml
exactly as written there, then the consequence they lead to. Refuses a verdict
on a mesh whose runs have failed calls, answer different questions, were served
by different models, or do not carry the settings they are named for.
"""

from __future__ import annotations

import argparse
import json
import sys
from math import comb
from pathlib import Path

DATASETS = {"2wikimultihopqa": 600, "hotpotqa": 300}
SETTINGS = {
    "n": {"name_anchor_span": None, "name_anchor_unicode": False, "name_anchor_raw_spans": False},
    "w6": {"name_anchor_span": 6, "name_anchor_unicode": True, "name_anchor_raw_spans": False},
    "r14": {"name_anchor_span": 14, "name_anchor_unicode": True, "name_anchor_raw_spans": True},
}
MATERIAL_BOUND = {"2wikimultihopqa": 6, "hotpotqa": 3}  # 1% of 600 and of 300
ANSWER_BOUND = {"2wikimultihopqa": 9, "hotpotqa": 6}
ARM = "constellation_typed"


def sign_p(b: int, w: int) -> float:
    n = b + w
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, w) + 1)) / 2**n) if n else 1.0


def load(runs: Path, dataset: str, setting: str) -> dict:
    path = runs / f"{dataset}_fresh_phx1144_{setting}.json"
    run = json.loads(path.read_text(encoding="utf-8"))
    if run.get("dataset") != dataset:
        sys.exit(f"{path.name}: dataset is {run.get('dataset')!r}")
    for key, want in SETTINGS[setting].items():
        if run.get(key) != want:
            sys.exit(f"{path.name}: {key} is {run.get(key)!r}, not {want!r}; not the {setting} run")
    if run.get("k_seeds") != 1 or run.get("top_k") != 50 or run.get("stable_ties"):
        sys.exit(f"{path.name}: not k_seeds=1, top_k=50, topk tie order")
    return run


def material(rows: dict, qids: list, a: str, b: str) -> tuple[int, int]:
    """(a holds the gold, b does not) and (b holds, a does not)."""
    ga = sum(rows[a][q]["gold_in_context"] and not rows[b][q]["gold_in_context"] for q in qids)
    gb = sum(rows[b][q]["gold_in_context"] and not rows[a][q]["gold_in_context"] for q in qids)
    return ga, gb


def answers(rows: dict, qids: list, a: str, b: str) -> tuple[int, int]:
    """a better, a worse than b on exact match."""
    better = sum(rows[a][q]["em"] > rows[b][q]["em"] for q in qids)
    worse = sum(rows[a][q]["em"] < rows[b][q]["em"] for q in qids)
    return better, worse


def ahead(better: int, worse: int) -> str:
    """(1) and (3): met if ahead at p < 0.05, undecided if ahead short of it,
    contradicted if not ahead."""
    if better <= worse:
        return "contradicted"
    return "met" if sign_p(better, worse) < 0.05 else "undecided"


def judge(ds: str, rows: dict, qids: list) -> dict:
    m, a = MATERIAL_BOUND[ds], ANSWER_BOUND[ds]
    v: dict = {}
    w_only, n_only = material(rows, qids, "w6", "n")
    b, w = answers(rows, qids, "w6", "n")
    if ds == "2wikimultihopqa":
        v["1"] = (
            ahead(w_only, n_only),
            f"w6 / n hold alone {w_only} / {n_only}, p={sign_p(w_only, n_only):.3g}",
        )
        v["3"] = (ahead(b, w), f"w6 better / worse {b} / {w}, p={sign_p(b, w):.3g}")
    v["2"] = ("met" if n_only <= m else "contradicted", f"w6 costs {n_only} (bound {m})")
    v["4"] = ("met" if w - b <= a else "contradicted", f"w6 worse minus better {w - b} (bound {a})")
    r_only, w_only2 = material(rows, qids, "r14", "w6")
    b, w = answers(rows, qids, "r14", "w6")
    v["5"] = (
        "met" if w_only2 <= m else "contradicted",
        f"r14 costs {w_only2} against w6, gains {r_only} (bound {m})",
    )
    v["6"] = (
        "met" if w - b <= a else "contradicted",
        f"r14 worse minus better {w - b} against w6 (bound {a})",
    )
    r_only, n_only2 = material(rows, qids, "r14", "n")
    b, w = answers(rows, qids, "r14", "n")
    v["7"] = (
        "met" if n_only2 <= m else "contradicted",
        f"r14 costs {n_only2} against n, gains {r_only} (bound {m})",
    )
    v["8"] = (
        "met" if w - b <= a else "contradicted",
        f"r14 worse minus better {w - b} against n (bound {a})",
    )
    return v


def consequence(verdicts: dict) -> str:
    """The consequence PHX-1144.yaml wrote for the combined verdicts."""
    if any(not isinstance(v, dict) for v in verdicts.values()):
        return (
            "a mesh has no verdict: the sitting decides nothing; "
            "resume it or report it as cut short"
        )

    def states(keys: tuple[str, ...]) -> list[str]:
        return [v[k][0] for v in verdicts.values() for k in keys if k in v]

    core = states(("1", "2", "3", "4"))
    if "contradicted" in core:
        return "the anchors stay narrow, both forms stay options, PHX-1140's set-aside reopens"
    if "undecided" in core:
        return "undecided: no default changes; resume with more 2Wiki questions"
    form = "r14" if all(s == "met" for s in states(("5", "6", "7", "8"))) else "w6"
    return f"the wide anchors become retrieve()'s default in {form}'s form, in a change of its own"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", type=Path)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    out: dict = {}
    for ds, size in DATASETS.items():
        runs = {s: load(args.runs, ds, s) for s in SETTINGS}
        rows = {
            s: {r["qid"]: r for r in run["answers"] if r.get("arm") == ARM}
            for s, run in runs.items()
        }
        qids = sorted(rows["n"])
        failed = {s: sum(r.get("model") is None for r in rows[s].values()) for s in rows}
        served = {s: sorted((runs[s].get("served_by_answer") or {}).keys()) for s in runs}
        print(
            f"\n== {ds}: {len(qids)} questions; failed {failed}; served {served}; "
            f"spent {[runs[s].get('spent_usd') for s in runs]} USD"
        )
        reason = None
        if len(qids) != size or any(sorted(rows[s]) != qids for s in rows):
            reason = f"the runs do not all answer the {size} drawn questions"
        elif any(failed.values()):
            reason = "a run has failed calls"
        elif len({tuple(v) for v in served.values()}) != 1:
            reason = "the runs were served by different models"
        if reason:
            print(f"   no verdict on this mesh: {reason} (PHX-1144.yaml)")
            out[ds] = f"none: {reason}"
            continue
        holds = {s: sum(bool(rows[s][q]["gold_in_context"]) for q in qids) for s in rows}
        em = {s: round(100 * sum(rows[s][q]["em"] for q in qids) / len(qids), 1) for s in rows}
        print(f"   material holds {holds}; EM {em}")
        v = judge(ds, rows, qids)
        for k in sorted(v):
            print(f"   ({k}) {v[k][0]:12s} {v[k][1]}")
        out[ds] = v
    result = consequence(out)
    print(f"\nconsequence: {result}")
    if args.json:
        args.json.write_text(
            json.dumps({"verdicts": out, "consequence": result}, indent=2), encoding="utf-8"
        )
        print(f"written: {args.json}")


if __name__ == "__main__":
    main()
