#!/usr/bin/env python
"""Build a mesh from a HippoRAG corpus by replaying its cached Kadmos readings.

    scripts/mesh_qa_mesh_ingest.py --dataset 2wikimultihopqa --root data/mesh-2wiki

No LLM, no network, no money: `scripts/mesh_qa_kadmos.py` already paid for one
Kadmos reading per passage and cached it; this replays those readings through
the shipped write path (`MeshParagraphReader`), so the mesh has the same linker,
identity resolution and typed edges a user's corpus gets (PHX-1110).

Prints the paragraph rate as it goes, because the founding read collapsed once
on a per-paragraph cost nobody was watching (PHX-1050).
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import shutil
import time
from pathlib import Path

from theogony.mesh.eval.qa_datasets import load_dataset
from theogony.mesh.eval.qa_mesh import ingest_cached_readings, load_readings
from theogony.mesh.runtime.oneiros_tick import MeshRuntime


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="2wikimultihopqa")
    ap.add_argument("--cache-dir", default=Path("data/raw/qa_bench"), type=Path)
    ap.add_argument(
        "--readings", type=Path, help="default: <cache-dir>/kadmos_readings_<dataset>.jsonl"
    )
    ap.add_argument("--root", type=Path, required=True, help="the mesh workspace to write")
    ap.add_argument("--max-paragraphs", type=int, default=0, help="0 = the whole corpus")
    ap.add_argument("--fresh", action="store_true", help="delete an existing workspace first")
    ap.add_argument("--every", type=int, default=200, help="progress line every N paragraphs")
    ap.add_argument(
        "--compact-every", type=int, default=200, help="compact the workspace every N paragraphs"
    )
    ap.add_argument(
        "--accrue-descriptions",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="fold later mentions into existing descriptions (PHX-1118), only from a mention "
        "that calls the node by its name (PHX-1121; --accrue-unnamed for every mention); "
        "on by default since PHX-1119, --no-accrue-descriptions builds the off arm",
    )
    ap.add_argument(
        "--accrue-unnamed",
        action="store_true",
        help="with --accrue-descriptions, also accrue from a mention that does not call the "
        "node by its name (lifts PHX-1121's first guard); PHX-1118's arm is "
        "--accrue-unnamed --no-keep-identity-vector",
    )
    ap.add_argument(
        "--keep-identity-vector",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="with --accrue-descriptions, leave each node's identity vector "
        "(description_vector) as it was created; only the description and the semantic "
        "vector follow the accrued text (PHX-1121). On by default since PHX-1119; "
        "--no-keep-identity-vector re-embeds it, as PHX-1118's arm did",
    )
    ap.add_argument(
        "--log-level",
        default="WARNING",
        help="level for the theogony loggers; INFO shows each flush and compaction with its cost",
    )
    ap.add_argument(
        "--naming-guard",
        choices=["v2", "names", "names_entities"],
        default="v2",
        help="which evidence admits a link onto an existing node: v2 (PHX-1051, today's), "
        "names (PHX-1122: the label must name the node), or names_entities (names for "
        "entity mentions, v2 for paragraph concepts)",
    )
    args = ap.parse_args()
    logging.basicConfig(format="%(asctime)s %(name)s %(message)s")
    logging.getLogger("theogony").setLevel(args.log_level.upper())

    readings_path = args.readings or (args.cache_dir / f"kadmos_readings_{args.dataset}.jsonl")
    data = load_dataset(args.dataset, args.cache_dir, max_questions=1000, seed=0)
    readings = load_readings(readings_path)
    total = (
        len(data.passages)
        if not args.max_paragraphs
        else min(len(data.passages), args.max_paragraphs)
    )
    print(
        f"dataset={args.dataset} passages={len(data.passages)} readings={len(readings)} "
        f"-> {total} paragraphs"
    )

    if args.fresh and args.root.exists():
        shutil.rmtree(args.root)
    runtime = MeshRuntime.open(args.root)
    started = time.perf_counter()

    def progress(n: int) -> None:
        if n % args.every == 0 or n == total:
            elapsed = time.perf_counter() - started
            print(
                f"  {n:6d}/{total}  {elapsed / n:.3f} s/paragraph  {elapsed / 60:.1f} min",
                flush=True,
            )

    result = asyncio.run(
        ingest_cached_readings(
            runtime,
            data.passages,
            readings,
            source_identifier=args.dataset,
            title=f"HippoRAG {args.dataset}",
            max_paragraphs=args.max_paragraphs,
            compact_every=args.compact_every,
            on_call=progress,
            accrue_descriptions=args.accrue_descriptions,
            accrue_unnamed=args.accrue_unnamed,
            revise_identity_vector=not args.keep_identity_vector,
            naming_guard=args.naming_guard,
        )
    )
    pruned = runtime.compact()
    elapsed = time.perf_counter() - started
    rep = result.report
    print(f"final compaction: versions pruned {sum(pruned.values())}")
    print(
        f"\nparagraphs {result.paragraphs}  replayed {result.hits}  missing {result.misses}  "
        f"{elapsed / 60:.1f} min ({elapsed / max(1, result.paragraphs):.3f} s/paragraph)"
    )
    keys = [
        k
        for k in rep
        if any(t in k for t in ("nodes", "edges", "relations", "llm", "mentions", "descriptions"))
    ]
    for k in sorted(keys):
        print(f"  {k}: {rep[k]}")
    print(f"  report_path: {rep['report_path']}")
    print(
        f"workspace {args.root}: chunks {runtime.nodes.chunk_count()} "
        f"consolidated {runtime.nodes.consolidated_count()}"
    )


if __name__ == "__main__":
    main()
