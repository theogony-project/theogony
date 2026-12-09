"""PHX-1150: the Colab notebook, the verdicts script and the registration agree.

The sitting runs on a Colab GPU, away from the test suite; what can drift is the
configuration. The notebook's reader file, model, revision, passes and prompt
files must be the ones PHX-1150.yaml committed, and the verdicts script must
judge by the registered rules.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from theogony.mesh.eval.qa_answers import QAAnswerResult
from theogony.mesh.eval.qa_datasets import POOLED_TYPES

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "phx1150_open_reader.ipynb"
READER = ROOT / "notebooks" / "phx1150_reader.py"
REGISTRATION = " ".join(
    (ROOT / "phoenix-backlog" / "PHX-1150.yaml").read_text(encoding="utf-8").split()
)
_spec = importlib.util.spec_from_file_location(
    "phx1150_verdicts", ROOT / "notebooks" / "phx1150_verdicts.py"
)
assert _spec is not None and _spec.loader is not None
verdicts = importlib.util.module_from_spec(_spec)
sys.modules["phx1150_verdicts"] = verdicts
_spec.loader.exec_module(verdicts)


def _config() -> dict[str, Any]:
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    for cell in cells:
        ast.parse(cell)  # every cell is valid Python
    config: dict[str, Any] = {}
    for node in ast.parse(cells[0]).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            config[node.targets[0].id] = ast.literal_eval(node.value)
    return config


def test_the_notebook_runs_the_registered_reader_on_the_registered_prompts() -> None:
    config = _config()
    assert config["REF"] == "feat/phx-1150-open-reader"
    reader = hashlib.sha256(READER.read_bytes()).hexdigest()
    assert config["READER_SHA256"] == reader == verdicts.READER_SHA256, (
        "the reader changed: register its new sha256 in PHX-1150.yaml, the notebook and "
        "the verdicts, or leave the reader as it was"
    )
    assert f"notebooks/phx1150_reader.py, sha256 {reader}" in REGISTRATION
    assert config["MODEL"] == verdicts.MODEL == "Qwen/Qwen2.5-3B-Instruct"
    assert config["MODEL"] in REGISTRATION
    assert (
        config["DTYPE"] == verdicts.DTYPE == "float16" and "It answers in float16" in REGISTRATION
    )
    assert config["REVISION"] == verdicts.REVISION == "aa8e72537993ba99e69dfaafa59ed015b17504d1"
    # the current sentence, not the superseded revision the amendment quotes
    assert f"{config['MODEL']} at revision {config['REVISION']}" in REGISTRATION
    assert config["PASSES"] == verdicts.ORDER_SEEDS == {"A": None, "B": 1150}
    assert "seed 1150" in REGISTRATION
    assert config["JOBS_SHA256"] == verdicts.JOBS_SHA256
    for name, digest in config["JOBS_SHA256"].items():
        assert f"qa_jobs_{name}.jsonl.gz, sha256 {digest}" in REGISTRATION, name


def test_the_verdicts_judge_by_the_registered_bounds() -> None:
    assert verdicts.R1_MOST_MOVED == 5 and "at most 5 questions differs" in REGISTRATION
    assert verdicts.R2_P == 0.01 and "p < 0.01" in REGISTRATION
    assert verdicts.R3_P == 0.05
    assert "at least one of the two differences has p < 0.05" in REGISTRATION
    assert "both differences have p < 0.05" in REGISTRATION
    assert verdicts.R4_P == 0.05 and "p ≥ 0.05" in REGISTRATION
    assert verdicts.R4_LEAST_DISCORDANT == 20
    assert "fewer than 20 of those questions are discordant" in REGISTRATION
    assert POOLED_TYPES["2wikimultihopqa"]["answer_unnamed"] == ("compositional", "inference")
    assert POOLED_TYPES["hotpotqa"]["answer_unnamed"] == ("bridge",)
    assert "2Wiki compositional and inference, HotpotQA bridge" in REGISTRATION
    assert verdicts.ARMS == ("closed_book", "passages", "vector_only", "constellation_typed")
    assert "closed_book, passages, vector_only and constellation_typed" in REGISTRATION
    assert "3 USD per dataset" in REGISTRATION
    for tag, digest in verdicts.DEEPSEEK_RUN_SHA256.items():
        assert f"{tag}_1000_phx1150_deepseek.json, sha256 {digest}" in REGISTRATION, tag


def _rows(
    ems: dict[str, list[float]],
    found: dict[str, list[bool]] | None = None,
    types: list[str] | None = None,
) -> list[QAAnswerResult]:
    """{arm: [em per question]} -> results, one hash per question and arm."""
    n = len(next(iter(ems.values())))
    return [
        QAAnswerResult(
            qid=f"q{i}",
            arm=arm,
            question="?",
            gold="g",
            answer="g" if em else "x",
            em=em,
            f1=em,
            gold_in_context=(found or {}).get(arm, [True] * n)[i],
            prompt_sha256=f"{arm}-{i}",
            question_type=(types or ["compositional"] * n)[i],
        )
        for arm, column in ems.items()
        for i, em in enumerate(column)
    ]


def _arms(n: int, **override: list[float]) -> dict[str, list[float]]:
    return {arm: override.get(arm, [0.0] * n) for arm in verdicts.ARMS}


L4 = "NVIDIA L4 | torch 2.9.0+cu126 | transformers 4.57.1"


def _pass(envs: list[str]) -> dict[str, Any]:
    return {"reader": {"gpu": envs[0].split(" | ")[0], "envs": envs}}


def test_r1_counts_the_questions_whose_exact_match_moved() -> None:
    n = 20
    a = _rows(_arms(n, passages=[1.0] * n))
    six = _rows(_arms(n, passages=[0.0] * 6 + [1.0] * (n - 6)))
    five = _rows(_arms(n, passages=[0.0] * 5 + [1.0] * (n - 5)))
    one = _pass([L4])
    assert verdicts.r1((one, a), (one, five))["verdict"] == "met"
    assert verdicts.r1((one, a), (one, six))["verdict"] == "contradicted"
    a100 = _pass(["NVIDIA A100-SXM4-40GB | torch 2.9.0+cu126 | transformers 4.57.1"])
    assert verdicts.r1((one, a), (a100, five))["verdict"] == "undecided"
    newer = _pass(["NVIDIA L4 | torch 2.9.0+cu126 | transformers 4.58.0"])
    assert verdicts.r1((one, a), (newer, five))["verdict"] == "undecided", "other libraries"
    mixed = _pass([L4, "NVIDIA L4 | torch 2.9.0+cu126 | transformers 4.58.0"])
    assert verdicts.r1((mixed, a), (mixed, five))["verdict"] == "undecided", "a resumed pass"


def test_r3_needs_one_reader_to_tell_the_arms_apart_and_both_to_contradict() -> None:
    n = 40

    def typed_ahead(by: int) -> list[QAAnswerResult]:
        return _rows(_arms(n, constellation_typed=[1.0] * by + [0.0] * (n - by)))

    def typed_behind(by: int) -> list[QAAnswerResult]:
        col = [1.0] * by + [0.0] * (n - by)
        return _rows(_arms(n, passages=col, vector_only=col))

    key = "constellation_typed_vs_passages"
    assert verdicts.r3(typed_ahead(20), typed_ahead(2))[key]["verdict"] == "met"
    assert verdicts.r3(typed_ahead(20), typed_behind(20))[key]["verdict"] == "contradicted"
    # one reader tells the arms apart, the other leans the other way without doing so
    assert verdicts.r3(typed_ahead(20), typed_behind(2))[key]["verdict"] == "undecided"
    assert verdicts.r3(typed_ahead(2), typed_behind(2))[key]["verdict"] == "undecided"
    # a difference of exactly zero has no sign
    assert verdicts.r3(typed_ahead(20), typed_ahead(0))[key]["verdict"] == "undecided"
    assert verdicts.r3(typed_ahead(20), typed_ahead(20), failed=3)[key]["verdict"].startswith(
        "undecided"
    )
    not_run = verdicts.r3(typed_ahead(20), None)["constellation_typed_vs_vector_only"]
    assert not_run["verdict"].startswith("not measured")


def test_r4_reads_only_the_unnamed_questions_both_materials_hold() -> None:
    n = 80
    types = ["compositional"] * 40 + ["comparison"] * 40
    # Of the 40 unnamed questions, the Constellation alone found 10 and won them;
    # where both found (30) the two arms are even, 10 / 10. On the 40 comparison
    # questions, which are not in the pool, the passages win every one.
    typed = [1.0] * 10 + [1.0] * 10 + [0.0] * 10 + [0.0] * 10 + [0.0] * 40
    passages = [0.0] * 10 + [0.0] * 10 + [1.0] * 10 + [0.0] * 10 + [1.0] * 40
    found = {"passages": [False] * 10 + [True] * 70}
    rows = _rows(_arms(n, constellation_typed=typed, passages=passages), found, types)
    r = verdicts.r4(rows, "2wikimultihopqa", rows)
    assert r["verdict"] == "met" and r["questions"] == 30
    assert (r["typed_better"], r["passages_better"]) == (10, 10)
    assert r["deepseek"] is not None and r["deepseek"]["questions"] == 30, "D reported beside"

    # where both found, the passages win 20 and the Constellation none
    own = [1.0] * 10 + [0.0] * 70
    lost = [0.0] * 10 + [1.0] * 20 + [0.0] * 50
    rows = _rows(_arms(n, constellation_typed=own, passages=lost), found, types)
    assert verdicts.r4(rows, "2wikimultihopqa", None)["verdict"] == "contradicted"

    few = [0.0] * 10 + [0.0] * 10 + [1.0] * 9 + [0.0] * 11 + [0.0] * 40
    rows = _rows(_arms(n, constellation_typed=[1.0] * 20 + [0.0] * 60, passages=few), found, types)
    r = verdicts.r4(rows, "2wikimultihopqa", None)
    assert r["verdict"] == "undecided", "19 discordant questions, under the registered 20"

    # HotpotQA's pool is its bridge questions; compositional is not one of its types
    assert verdicts.r4(rows, "hotpotqa", None)["reason"] == "no such question"


def _registered_pass(label: str) -> dict[str, Any]:
    return {
        "answered_by": {verdicts.MODEL: 4000},
        "reader": {
            "model": verdicts.MODEL,
            "revision": verdicts.REVISION,
            "order_seed": verdicts.ORDER_SEEDS[label],
            "jobs_sha256": verdicts.JOBS_SHA256["hotpotqa"],
            "reader_sha256": verdicts.READER_SHA256,
            "dtype": verdicts.DTYPE,
            "limit": None,
        },
    }


def test_a_pass_that_is_not_the_registered_one_is_refused() -> None:
    verdicts.check_open_pass("B", _registered_pass("B"), "hotpotqa", "B")
    for key, value in (
        ("reader_sha256", "0" * 64),
        ("limit", 12),
        ("dtype", "bfloat16"),
        ("order_seed", None),
        ("revision", "main"),
        ("jobs_sha256", verdicts.JOBS_SHA256["2wikimultihopqa"]),
    ):
        run = _registered_pass("B")
        run["reader"][key] = value
        with pytest.raises(SystemExit, match="not the registered pass"):
            verdicts.check_open_pass("B", run, "hotpotqa", "B")


def test_the_deepseek_pass_counts_its_failed_calls_and_names_one_model() -> None:
    run = {"model": verdicts.DEEPSEEK, "answered_by": {"deepseek-chat": 3998, "none": 2}}
    assert verdicts.check_deepseek("D", run) == 2
    with pytest.raises(SystemExit, match="not by deepseek-chat"):
        verdicts.check_deepseek("D", {**run, "answered_by": {"claude-sonnet": 4000}})
    with pytest.raises(SystemExit, match="more than one model"):
        verdicts.check_deepseek("D", {**run, "served_by_answer": {"a": 1, "b": 1}})


def _notebook_function(name: str) -> Any:
    """A function the notebook defines, compiled on its own (it uses only `print`)."""
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    for cell in nb["cells"]:
        if cell["cell_type"] != "code":
            continue
        for node in ast.parse("".join(cell["source"])).body:
            if isinstance(node, ast.FunctionDef) and node.name == name:
                scope: dict[str, Any] = {}
                exec(compile(ast.Module([node], []), str(NOTEBOOK), "exec"), scope)
                return scope[name]
    raise AssertionError(f"the notebook defines no {name}()")


def test_the_notebook_cuts_a_torn_row_before_the_reader_resumes(tmp_path: Path) -> None:
    whole_lines = _notebook_function("whole_lines")
    row = json.dumps({"i": 0, "answer": "Zürich", "env": "L4"}, ensure_ascii=False) + "\n"
    kept = tmp_path / "a.partial"
    kept.write_text(row * 2, encoding="utf-8")
    whole_lines(kept)
    assert kept.read_text(encoding="utf-8") == row * 2, "whole rows are left alone"
    # torn inside the "ü", so the tail is not even UTF-8
    torn = tmp_path / "b.partial"
    blob = (row * 2).encode("utf-8")
    torn.write_bytes(blob + blob[: blob.index("ü".encode()) + 1])
    whole_lines(torn)
    assert torn.read_text(encoding="utf-8") == row * 2
    only = tmp_path / "c.partial"
    only.write_bytes(b'{"i": 0, "ans')
    whole_lines(only)
    assert only.read_bytes() == b"", "a file of one torn row is emptied and answered again"


def _last_code_cell() -> str:
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    return "".join([c for c in nb["cells"] if c["cell_type"] == "code"][-1]["source"])


def test_the_pack_cell_needs_nothing_an_earlier_cell_defines() -> None:
    """Run alone in a fresh session, the last cell must still pack what is on
    Drive. On 2026-12-09 it was run that way and stopped on a name only the
    clone cell sets."""
    import builtins

    tree = ast.parse(_last_code_cell())
    defined = set(dir(builtins))
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            defined.add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            defined.update((a.asname or a.name).split(".")[0] for a in node.names)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, ast.arg):
            defined.add(node.arg)
    used = {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
    }
    assert used <= defined, f"names only an earlier cell defines: {sorted(used - defined)}"
    assert f'W = pathlib.Path("{_config()["WORK"]}")' in _last_code_cell()


def test_the_pack_cell_packs_finished_and_partial_passes(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import gzip
    import types
    import zipfile

    work, content = tmp_path / "drive", tmp_path / "content"
    (work / "answers").mkdir(parents=True)
    (work / "logs").mkdir()
    content.mkdir()
    with gzip.open(work / "answers" / "hotpotqa_A.jsonl.gz", "wt", encoding="utf-8") as fh:
        fh.write(json.dumps({"envs": ["Tesla T4 | torch 2 | transformers 5"], "dtype": "float16"}))
        fh.write("\n")
    (work / "answers" / "hotpotqa_B.jsonl.gz.partial").write_text('{"i": 0}\n{"i": 1}\n')
    (work / "logs" / "setup.log").write_text("cloned\n")
    downloaded: list[str] = []
    colab = types.ModuleType("google.colab")
    colab.drive = types.SimpleNamespace(mount=lambda path: None)  # type: ignore[attr-defined]
    colab.files = types.SimpleNamespace(download=downloaded.append)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "google", types.ModuleType("google"))
    monkeypatch.setitem(sys.modules, "google.colab", colab)
    source = (
        _last_code_cell().replace(_config()["WORK"], str(work)).replace("/content", str(content))
    )
    exec(compile(source, "pack_cell", "exec"), {})  # a fresh session: no earlier cell's names
    assert downloaded == [str(content / "phx1150_results.zip")]
    meta = json.loads((work / "meta.json").read_text())
    assert meta["commit"] is None
    assert meta["passes"]["hotpotqa_A.jsonl.gz"]["finished"] is True
    assert meta["passes"]["hotpotqa_B.jsonl.gz.partial"] == {"finished": False, "rows": 2}
    names = set(zipfile.ZipFile(downloaded[0]).namelist())
    assert {"answers/hotpotqa_B.jsonl.gz.partial", "logs/setup.log", "meta.json"} <= names
