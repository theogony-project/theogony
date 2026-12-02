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
        "undecided if ahead short of it",
        "(7) and (8)",
    ):
        assert phrase in " ".join(registration.split()), phrase


def _rows(spec: dict[str, list[tuple[bool, float]]]) -> tuple[dict, list[str]]:
    """{setting: [(gold_in_context, em), ...]} -> rows keyed by setting and qid."""
    n = len(next(iter(spec.values())))
    qids = [f"q{i}" for i in range(n)]
    rows = {
        s: {q: {"gold_in_context": g, "em": e} for q, (g, e) in zip(qids, cells, strict=True)}
        for s, cells in spec.items()
    }
    return rows, qids


def test_the_verdicts_follow_the_registered_rules() -> None:
    # 600 questions: w6 holds the gold alone on 30, n alone on 2; w6 better 40, worse 10;
    # r14 equals w6 except on 3 questions where it loses the material and the answer.
    spec: dict[str, list[tuple[bool, float]]] = {"n": [], "w6": [], "r14": []}
    for i in range(600):
        n_cell = (i < 2 or 32 <= i < 300, 1.0 if 50 <= i < 60 or 100 <= i < 400 else 0.0)
        w_cell = (2 <= i < 300, 1.0 if 10 <= i < 50 or 100 <= i < 400 else 0.0)
        r_cell = (w_cell[0] and not 200 <= i < 203, 0.0 if 200 <= i < 203 else w_cell[1])
        spec["n"].append(n_cell)
        spec["w6"].append(w_cell)
        spec["r14"].append(r_cell)
    rows, qids = _rows(spec)
    v = verdicts.judge("2wikimultihopqa", rows, qids)
    assert v["1"][0] == "met" and "30 / 2" in v["1"][1]
    assert v["3"][0] == "met" and "40 / 10" in v["3"][1]
    assert v["2"][0] == "met"  # w6 costs 2 <= 6
    assert v["4"][0] == "met"
    assert v["5"][0] == "met" and "costs 3 against w6" in v["5"][1]
    assert verdicts.consequence(
        {"2wikimultihopqa": v, "hotpotqa": {k: v[k] for k in "245678"}}
    ).endswith("in r14's form, in a change of its own")


def test_ahead_but_short_of_significance_is_undecided() -> None:
    assert verdicts.ahead(12, 8) == "undecided"
    assert verdicts.ahead(8, 8) == "contradicted"
    assert verdicts.ahead(30, 5) == "met"
    undecided = {
        "2wikimultihopqa": {
            "1": ("met", ""),
            "3": ("undecided", ""),
            "2": ("met", ""),
            "4": ("met", ""),
        }
    }
    assert verdicts.consequence(undecided).startswith("undecided")
    assert verdicts.consequence({"2wikimultihopqa": "none: a run has failed calls"}).startswith(
        "a mesh has no verdict"
    )


def test_a_bound_one_past_its_limit_contradicts() -> None:
    spec: dict[str, list[tuple[bool, float]]] = {"n": [], "w6": [], "r14": []}
    for i in range(300):
        held = i < 4  # n holds the gold on 4 questions w6 misses: one past HotpotQA's 3
        spec["n"].append((True, 0.0))
        spec["w6"].append((not held, 0.0))
        spec["r14"].append((not held, 0.0))
    rows, qids = _rows(spec)
    v = verdicts.judge("hotpotqa", rows, qids)
    assert v["2"][0] == "contradicted"
    assert "1" not in v and "3" not in v
