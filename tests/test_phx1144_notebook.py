"""PHX-1144: the Colab notebook, the verdicts script and the registration agree.

The sitting runs on Colab, away from the test suite; what can drift is the
configuration. The notebook's settings must be the ones the verdicts script
checks each run for, and its sizes, seed and bounds the ones PHX-1144.yaml
committed.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "phx1144_fresh_questions.ipynb"
_spec = importlib.util.spec_from_file_location(
    "phx1144_verdicts", ROOT / "notebooks" / "phx1144_verdicts.py"
)
assert _spec is not None and _spec.loader is not None
verdicts = importlib.util.module_from_spec(_spec)
sys.modules["phx1144_verdicts"] = verdicts
_spec.loader.exec_module(verdicts)


def _config() -> dict:
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    for cell in cells:
        ast.parse(cell)  # every cell is valid Python
    config: dict = {}
    for node in ast.parse(cells[0]).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            config[node.targets[0].id] = ast.literal_eval(node.value)
    return config


def _flags_to_settings(flags: list[str]) -> dict:
    span = (
        int(flags[flags.index("--name-anchor-span") + 1]) if "--name-anchor-span" in flags else None
    )
    return {
        "name_anchor_span": span,
        "name_anchor_unicode": "--name-anchor-unicode" in flags,
        "name_anchor_raw_spans": "--name-anchor-raw-spans" in flags,
    }


def test_the_notebook_runs_the_settings_the_verdicts_check() -> None:
    config = _config()
    assert {
        name: _flags_to_settings(flags) for name, flags in config["SETTINGS"].items()
    } == verdicts.SETTINGS


def test_the_sizes_seed_and_bounds_are_the_registered_ones() -> None:
    config = _config()
    assert config["N"] == {"2wikimultihopqa": 600, "hotpotqa": 300}
    assert config["SEED"] == 1144
    assert config["ALLOW_PEAK"] is False
    assert verdicts.MATERIAL_BOUND == {"2wikimultihopqa": 6, "hotpotqa": 3}
    assert verdicts.ANSWER_BOUND == {"2wikimultihopqa": 9, "hotpotqa": 6}
    registration = (ROOT / "phoenix-backlog" / "PHX-1144.yaml").read_text(encoding="utf-8")
    for phrase in (
        "600 unseen 2Wiki",
        "300 unseen HotpotQA",
        "seed 1144",
        "at most 6 on 2Wiki, 3 on HotpotQA",
        "on at most 9 (2Wiki) or 6",
    ):
        assert phrase in " ".join(registration.split()), phrase
