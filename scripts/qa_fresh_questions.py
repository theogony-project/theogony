#!/usr/bin/env python
"""Draw benchmark questions no measurement has seen, in the HippoRAG_v2 layout.

    scripts/qa_fresh_questions.py --dataset 2wikimultihopqa --release dev.json \\
        --exclude data/raw/qa_bench/2wikimultihopqa.json \\
        --exclude-corpus data/raw/qa_bench/2wikimultihopqa_corpus.json \\
        --n 600 --seed 1144 --out-dir data/raw/qa_fresh

The HippoRAG_v2 files every measurement since PHX-1110 reads hold exactly 1,000
questions per dataset, so a different sampling seed returns the same set
(PHX-1143). Unseen questions come from the dataset's own release (2Wiki's and
HotpotQA's dev sets), minus the 1,000. This writes ``<out-dir>/<dataset>.json``,
the drawn questions as the release has them, and
``<out-dir>/<dataset>_corpus.json``, the union of their context paragraphs
joined the way HippoRAG_v2 joined them, so ``load_dataset(dataset, out_dir)``
reads them unchanged and the reader, the mesh and the answer harness run on
them as on the record's sets (PHX-1144).

It refuses to write anything a premise does not hold for:
- every excluded question is found in the release, by id (else "unseen" cannot
  be checked);
- no drawn question is among the excluded, by id or by question text;
- with ``--exclude-corpus``, the join reproduces HippoRAG_v2's own corpus text
  for the excluded questions' paragraphs on at least 95% of them.
"""

from __future__ import annotations

import argparse
import ast
import json
import random
from collections.abc import Iterable
from pathlib import Path
from typing import Any

# How HippoRAG_v2 joined a paragraph's sentences into one passage: 2Wiki's
# sentences carry no leading space, HotpotQA's do. Measured against the cached
# corpora: " ".join reproduces all 2,000 2Wiki paragraphs checked, "".join 1,990
# of 2,000 HotpotQA ones.
JOIN = {"2wikimultihopqa": " ", "hotpotqa": ""}


def read_release(path: Path) -> list[dict[str, Any]]:
    """A release file as a list of rows: JSON array, JSON lines, or parquet."""
    if path.suffix == ".parquet":
        import pyarrow.parquet as pq

        return [dict(row) for row in pq.read_table(path).to_pylist()]
    text = path.read_text(encoding="utf-8")
    stripped = text.lstrip()
    if stripped.startswith("["):
        return list(json.loads(text))
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _parsed(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return ast.literal_eval(value)
    return value


def context_pairs(row: dict[str, Any]) -> list[tuple[str, list[str]]]:
    """``[(title, sentences), ...]`` from a list of pairs or a columnar dict."""
    ctx = _parsed(row.get("context") or [])
    if isinstance(ctx, dict):
        titles = list(ctx.get("title") or [])
        sentences = list(ctx.get("sentences") or ctx.get("content") or [])
        return [(str(t), [str(s) for s in ss]) for t, ss in zip(titles, sentences, strict=False)]
    return [(str(t), [str(s) for s in ss]) for t, ss in ctx]


def supporting_pairs(row: dict[str, Any]) -> list[list[Any]]:
    facts = _parsed(row.get("supporting_facts") or [])
    if isinstance(facts, dict):
        titles = list(facts.get("title") or [])
        ids = list(facts.get("sent_id") or [])
        return [[str(t), int(i)] for t, i in zip(titles, ids, strict=False)]
    return [[str(t), int(i)] for t, i in facts]


def row_id(row: dict[str, Any]) -> str:
    return str(row.get("_id") or row.get("id") or "")


def normalised(row: dict[str, Any]) -> dict[str, Any]:
    """The row in the release's list-of-pairs layout, which load_dataset reads."""
    out = dict(row)
    out["_id"] = row_id(row)
    out["context"] = [[t, ss] for t, ss in context_pairs(row)]
    out["supporting_facts"] = supporting_pairs(row)
    return out


def corpus_of(rows: Iterable[dict[str, Any]], join: str) -> list[dict[str, str]]:
    """The union of the rows' context paragraphs, first text per title kept."""
    seen: dict[str, str] = {}
    for row in rows:
        for title, sentences in context_pairs(row):
            seen.setdefault(title, join.join(sentences))
    return [{"title": t, "text": x} for t, x in seen.items()]


def draw(
    release: list[dict[str, Any]],
    excluded: list[dict[str, Any]],
    *,
    n: int,
    seed: int,
) -> list[dict[str, Any]]:
    """``n`` rows of the release that are not among ``excluded``, in a seeded order."""
    by_id = {row_id(r): r for r in release}
    missing = [row_id(r) for r in excluded if row_id(r) not in by_id]
    if missing:
        raise SystemExit(
            f"{len(missing)} of the {len(excluded)} excluded questions are not in the release "
            f"(e.g. {missing[:3]}): it is not the release they were drawn from, so "
            "'unseen' cannot be checked"
        )
    gone_ids = {row_id(r) for r in excluded}
    gone_text = {str(r.get("question", "")).strip() for r in excluded}
    pool = [
        r
        for r in release
        if row_id(r) not in gone_ids and str(r.get("question", "")).strip() not in gone_text
    ]
    pool.sort(key=row_id)  # the release's own order must not decide the draw
    if n > len(pool):
        raise SystemExit(f"asked for {n} questions, the release has {len(pool)} unseen ones")
    drawn = random.Random(seed).sample(pool, n)
    assert not {row_id(r) for r in drawn} & gone_ids
    return [normalised(r) for r in drawn]


def join_check(
    release: list[dict[str, Any]],
    excluded: list[dict[str, Any]],
    reference_corpus: list[dict[str, Any]],
    join: str,
) -> float:
    """Share of the excluded questions' paragraphs whose joined text equals
    HippoRAG_v2's corpus text for that title."""
    reference = {str(p["title"]): str(p["text"]) for p in reference_corpus}
    by_id = {row_id(r): r for r in release}
    total = same = 0
    for row in excluded:
        for title, sentences in context_pairs(by_id[row_id(row)]):
            if title in reference:
                total += 1
                same += reference[title] == join.join(sentences)
    return same / total if total else 0.0


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--dataset", choices=sorted(JOIN), required=True)
    ap.add_argument("--release", type=Path, required=True, help="the dataset's own dev file")
    ap.add_argument("--exclude", type=Path, required=True, help="HippoRAG_v2's question file")
    ap.add_argument(
        "--exclude-corpus", type=Path, help="HippoRAG_v2's corpus file, for the join check"
    )
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--seed", type=int, default=1144)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()

    release = read_release(args.release)
    excluded = json.loads(args.exclude.read_text(encoding="utf-8"))
    join = JOIN[args.dataset]
    print(f"{args.dataset}: release {len(release)} questions, excluded {len(excluded)}")
    if args.exclude_corpus:
        share = join_check(
            release, excluded, json.loads(args.exclude_corpus.read_text(encoding="utf-8")), join
        )
        print(f"join {join!r} reproduces HippoRAG_v2's corpus text on {share:.1%} of paragraphs")
        if share < 0.95:
            raise SystemExit("the join does not reproduce HippoRAG_v2's corpus; refusing")
    drawn = draw(release, excluded, n=args.n, seed=args.seed)
    corpus = corpus_of(drawn, join)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / f"{args.dataset}.json").write_text(
        json.dumps(drawn, ensure_ascii=False), encoding="utf-8"
    )
    (args.out_dir / f"{args.dataset}_corpus.json").write_text(
        json.dumps(corpus, ensure_ascii=False), encoding="utf-8"
    )
    types: dict[str, int] = {}
    for row in drawn:
        types[str(row.get("type"))] = types.get(str(row.get("type")), 0) + 1
    print(
        f"drew {len(drawn)} unseen questions (seed {args.seed}), "
        f"{len(corpus)} passages, types {types}"
    )


if __name__ == "__main__":
    main()
