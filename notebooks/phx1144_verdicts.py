#!/usr/bin/env python
"""PHX-1144 verdicts, standard library only, written before the sitting.

    python notebooks/phx1144_verdicts.py <runs dir> [--json verdicts.json]

Reads ``<dataset>_fresh_phx1144_<setting>.json`` for the settings n, w6 and r14
on 2wikimultihopqa and hotpotqa, as notebooks/phx1144_fresh_questions.ipynb
writes them, and applies the six expectations of phoenix-backlog/PHX-1144.yaml
exactly as written there. Refuses a verdict on a run with failed calls, on runs
whose question sets differ, and on runs that do not carry the anchor settings
they are named for.
"""

from __future__ import annotations

import argparse
import json
import sys
from math import comb
from pathlib import Path

DATASETS = ("2wikimultihopqa", "hotpotqa")
SETTINGS = {
    "n": {"name_anchor_span": None, "name_anchor_unicode": False, "name_anchor_raw_spans": False},
    "w6": {"name_anchor_span": 6, "name_anchor_unicode": True, "name_anchor_raw_spans": False},
    "r14": {"name_anchor_span": 14, "name_anchor_unicode": True, "name_anchor_raw_spans": True},
}
MATERIAL_BOUND = {"2wikimultihopqa": 6, "hotpotqa": 3}  # 1% of 600 and of 300
ANSWER_BOUND = {"2wikimultihopqa": 9, "hotpotqa": 6}


def sign_p(b: int, w: int) -> float:
    n = b + w
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, w) + 1)) / 2**n) if n else 1.0


def load(runs: Path, dataset: str, setting: str) -> dict:
    path = runs / f"{dataset}_fresh_phx1144_{setting}.json"
    run = json.loads(path.read_text(encoding="utf-8"))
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", type=Path)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    out: dict = {}
    for ds in DATASETS:
        runs = {s: load(args.runs, ds, s) for s in SETTINGS}
        rows = {s: {r["qid"]: r for r in run["answers"]} for s, run in runs.items()}
        qids = sorted(rows["n"])
        if any(sorted(rows[s]) != qids for s in rows):
            sys.exit(f"{ds}: the three runs answered different questions")
        failed = {s: sum(r.get("model") is None for r in rows[s].values()) for s in rows}
        served = {s: runs[s].get("served_by_answer") for s in runs}
        print(
            f"\n== {ds}: {len(qids)} questions; failed {failed}; served {served}; "
            f"spent {[runs[s].get('spent_usd') for s in runs]} USD"
        )
        res: dict = {"questions": len(qids), "failed": failed, "served": served}
        if any(failed.values()):
            print("   a run has failed calls: no verdict on this mesh (PHX-1144.yaml)")
            res["verdicts"] = "none: failed calls"
            out[ds] = res
            continue

        holds = {s: sum(bool(rows[s][q]["gold_in_context"]) for q in qids) for s in rows}
        em = {s: round(100 * sum(rows[s][q]["em"] for q in qids) / len(qids), 1) for s in rows}
        print(f"   material holds {holds}; EM {em}")
        res.update(holds=holds, em=em)
        v: dict = {}
        w_only, n_only = material(rows, qids, "w6", "n")
        if ds == "2wikimultihopqa":
            p = sign_p(w_only, n_only)
            v["1"] = (
                "met" if w_only > n_only and p < 0.05 else "contradicted",
                f"{w_only} / {n_only}, p={p:.3g}",
            )
            b, w = answers(rows, qids, "w6", "n")
            p = sign_p(b, w)
            v["3"] = ("met" if b > w and p < 0.05 else "contradicted", f"{b} / {w}, p={p:.3g}")
        v["2"] = (
            "met" if n_only <= MATERIAL_BOUND[ds] else "contradicted",
            f"w6 costs {n_only} (bound {MATERIAL_BOUND[ds]})",
        )
        b, w = answers(rows, qids, "w6", "n")
        v["4"] = (
            "met" if w - b <= ANSWER_BOUND[ds] else "contradicted",
            f"worse minus better {w - b} (bound {ANSWER_BOUND[ds]}); {b} / {w}",
        )
        r_only, w_only2 = material(rows, qids, "r14", "w6")
        v["5"] = (
            "met" if w_only2 <= MATERIAL_BOUND[ds] else "contradicted",
            f"r14 costs {w_only2}, gains {r_only} (bound {MATERIAL_BOUND[ds]})",
        )
        b, w = answers(rows, qids, "r14", "w6")
        v["6"] = (
            "met" if w - b <= ANSWER_BOUND[ds] else "contradicted",
            f"worse minus better {w - b} (bound {ANSWER_BOUND[ds]}); {b} / {w}",
        )
        for k in sorted(v):
            print(f"   ({k}) {v[k][0]:12s} {v[k][1]}")
        res["verdicts"] = v
        out[ds] = res
    if args.json:
        args.json.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(f"\nwritten: {args.json}")


if __name__ == "__main__":
    main()
