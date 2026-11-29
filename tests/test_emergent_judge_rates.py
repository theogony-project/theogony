"""PHX-1126: the emergent judge counts a provider error apart, not as a "no"."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "mesh_emergent_judge.py"
_spec = importlib.util.spec_from_file_location("mesh_emergent_judge", _SCRIPT)
assert _spec is not None and _spec.loader is not None
judge = importlib.util.module_from_spec(_spec)
sys.modules["mesh_emergent_judge"] = judge
_spec.loader.exec_module(judge)


def _row(group: str, related: object, reason: str = "", degree: int = 2) -> dict:
    return {
        "group": group,
        "related": related,
        "confidence": 0.8 if related else None,
        "reason": reason,
        "target_in_degree": degree,
    }


def test_errors_and_unparsed_replies_stay_out_of_the_rate() -> None:
    rows = [
        _row("emergent", True),
        _row("emergent", False),
        _row("emergent", None, "error: 503"),
        _row("emergent", None, "not json"),
        _row("control", False),
    ]
    e = judge.group_rates(rows, "emergent")
    assert (e["pairs"], e["judged"], e["errors"], e["unparsed"]) == (4, 2, 1, 1)
    assert e["rate"] == 0.5, "one yes of two judged, not of four rows"
    assert judge.group_rates(rows, "control")["rate"] == 0.0
