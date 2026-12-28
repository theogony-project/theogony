"""The Gen-1 MNLM pre-study's result files were never measured, and say so (PHX-1151).

No model output was read or rated for any of them. The first two tests keep the
proof: the committed figures come out again with no model at all. The others keep
the label, on the committed files and on whatever the stubs write next.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from theogony.agents.mnlm.dbb20 import MiniDBB20
from theogony.agents.mnlm.musique import MiniMuSiQue

RESEARCH = Path(__file__).resolve().parents[2] / "docs" / "research" / "mnlm"
LEGACY = RESEARCH / "poc_legacy"


class _ReturnsNothing:
    def run(self, mesh_input: Any) -> dict[str, Any]:
        return {"primitives": []}


def test_the_committed_musique_answers_are_a_random_draw(tmp_path: Path) -> None:
    committed = json.loads((LEGACY / "mini_musique_results.json").read_text())
    mq = MiniMuSiQue(num_questions=50)
    mq.generate()
    again = mq.evaluate_mnlm(None, output_path=tmp_path / "out.json")
    assert again["results"] == committed["results"]
    assert again["overall_accuracy"] == committed["overall_accuracy"] == 0.66
    assert again["status"] == committed["status"] == "not_measured"
    assert again["model"] is committed["model"] is None


def test_the_committed_dbb20_score_needs_no_model(tmp_path: Path) -> None:
    committed = json.loads((LEGACY / "mini_dbb20_results.json").read_text())
    dbb = MiniDBB20()
    dbb.generate()
    again = dbb.evaluate(_ReturnsNothing(), output_path=tmp_path / "out.json")
    assert again["results"] == committed["results"]
    assert again["accuracy"] == committed["accuracy"] == 0.55
    assert {r["predicted_direction"] for r in committed["results"]} == {"a_to_b"}
    assert again["status"] == committed["status"] == "not_measured"


@pytest.mark.parametrize(
    ("path", "label"),
    [
        ("poc_legacy/mini_monkey3_results.md", "Not a measurement"),
        ("poc/mini_monkey3_results.md", "Not a measurement"),
        ("poc_legacy/mini_monkey3_rating_sheet.md", "Never filled in"),
        ("poc_legacy/poc_run_report.md", "Never filled in"),
    ],
)
def test_the_committed_pages_open_with_their_label(path: str, label: str) -> None:
    head = (RESEARCH / path).read_text(encoding="utf-8").splitlines()[:4]
    assert any(label in line and "PHX-1151" in line for line in head), head
