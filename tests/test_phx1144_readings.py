"""PHX-1144: the reading's progress, counted by passage text, and the retry of failures.

scripts/mesh_qa_kadmos.py caches a failed call as an empty reading and treats
it as done, so the notebook needs a count that tells read, failed and unread
apart, and a way to put the failed ones back up for reading.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from theogony.mesh.ingestion.replay import reading_key

_SCRIPT = Path(__file__).resolve().parents[1] / "notebooks" / "phx1144_readings.py"
_spec = importlib.util.spec_from_file_location("phx1144_readings", _SCRIPT)
assert _spec is not None and _spec.loader is not None
readings = importlib.util.module_from_spec(_spec)
sys.modules["phx1144_readings"] = readings
_spec.loader.exec_module(readings)


def _setup(tmp_path: Path, texts: list[str], rows: list[str]) -> None:
    corpus = [{"title": f"T{i}", "text": t} for i, t in enumerate(texts)]
    (tmp_path / "2wikimultihopqa_corpus.json").write_text(json.dumps(corpus), encoding="utf-8")
    (tmp_path / "kadmos_readings_2wikimultihopqa.jsonl").write_text(
        "".join(f"{r}\n" for r in rows), encoding="utf-8"
    )


def _row(text: str, reading: dict) -> str:
    return json.dumps({"key": reading_key(text), "reading": reading})


def test_read_empty_and_unread_are_told_apart(tmp_path: Path) -> None:
    _setup(tmp_path, ["a", "b", "c", "a"], [_row("a", {"concepts": [1]}), _row("b", {}), '{"torn'])
    st = readings.status(tmp_path, "2wikimultihopqa")
    assert st == {"passages": 4, "texts": 3, "read": 1, "empty": 1, "unread": 1}


def test_a_later_row_for_the_same_text_wins(tmp_path: Path) -> None:
    _setup(tmp_path, ["a"], [_row("a", {}), _row("a", {"concepts": [1]})])
    assert readings.status(tmp_path, "2wikimultihopqa")["read"] == 1


def test_drop_empty_puts_failures_back_up_for_reading(tmp_path: Path) -> None:
    _setup(tmp_path, ["a", "b"], [_row("a", {"concepts": [1]}), _row("b", {}), '{"torn'])
    assert readings.drop_empty(tmp_path, "2wikimultihopqa") == 2
    st = readings.status(tmp_path, "2wikimultihopqa")
    assert st["read"] == 1 and st["empty"] == 0 and st["unread"] == 1
    assert not (tmp_path / "kadmos_readings_2wikimultihopqa.jsonl.tmp").exists()
