#!/usr/bin/env python
"""PHX-1144: how far the reading of a fresh corpus is, and the retry of failures.

    python notebooks/phx1144_readings.py <fresh dir> <dataset> [--drop-empty] [--json out.json]

Counts the corpus's distinct passage texts and, of those, the ones with a
non-empty reading, the ones read empty (``scripts/mesh_qa_kadmos.py`` caches a
failed call as an empty reading and treats it as done), and the ones not read
yet. ``--drop-empty`` rewrites the readings file without its empty rows, so the
next reading pass retries them; torn lines from an interrupted write go too.
Exit status 0 when every passage text has a non-empty reading.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from theogony.mesh.ingestion.replay import reading_key


def status(fresh: Path, dataset: str) -> dict[str, int]:
    corpus = json.loads((fresh / f"{dataset}_corpus.json").read_text(encoding="utf-8"))
    keys = {reading_key(str(p["text"])) for p in corpus}
    readings: dict[str, bool] = {}
    path = fresh / f"kadmos_readings_{dataset}.jsonl"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            key = row.get("key")
            if isinstance(key, str):
                # A later row for the same key wins, as in the reader's own cache.
                readings[key] = bool(row.get("reading"))
    read = sum(1 for k in keys if readings.get(k) is True)
    empty = sum(1 for k in keys if readings.get(k) is False)
    return {
        "passages": len(corpus),
        "texts": len(keys),
        "read": read,
        "empty": empty,
        "unread": len(keys) - read - empty,
    }


def drop_empty(fresh: Path, dataset: str) -> int:
    """Rewrite the readings file keeping only parseable rows with a reading."""
    path = fresh / f"kadmos_readings_{dataset}.jsonl"
    if not path.exists():
        return 0
    kept, dropped = [], 0
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            dropped += 1
            continue
        if isinstance(row.get("key"), str) and row.get("reading"):
            kept.append(line)
        else:
            dropped += 1
    tmp = path.with_suffix(".jsonl.tmp")
    tmp.write_text("".join(f"{line}\n" for line in kept), encoding="utf-8")
    tmp.replace(path)
    return dropped


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("fresh", type=Path)
    ap.add_argument("dataset")
    ap.add_argument("--drop-empty", action="store_true")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    if args.drop_empty:
        print(f"dropped {drop_empty(args.fresh, args.dataset)} empty or torn rows")
    st = status(args.fresh, args.dataset)
    print(json.dumps(st))
    if args.json:
        args.json.write_text(json.dumps(st), encoding="utf-8")
    sys.exit(0 if st["empty"] == 0 and st["unread"] == 0 else 1)


if __name__ == "__main__":
    main()
