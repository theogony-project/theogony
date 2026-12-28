"""The runner of the LongMemEval pilot (PHX-1152): what it reads, pays and stops on."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from theogony.agents.llm import LLMResult
from theogony.agents.spend import SpendLimitedLLM
from theogony.mesh.eval.longmemeval import HistoryQuestion
from theogony.mesh.eval.qa_retrieval import QAQuestion
from theogony.mesh.ingestion.kadmos_v2 import paragraph_prompt
from theogony.mesh.ingestion.replay import load_readings

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def run(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(
        "mesh_longmemeval_run", SCRIPTS / "mesh_longmemeval_run.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


class _Paid:
    """Answers one paragraph, never the other, and bills both."""

    model_id = "stub"

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def worst_case_cost_usd(self, input_tokens: int, output_tokens: int) -> float:
        return 0.01

    async def complete(self, prompt: str, **_: Any) -> LLMResult:
        self.prompts.append(prompt)
        good = {"concepts": [{"label": "Brompton"}], "relations": [], "paragraph_concept": None}
        text = json.dumps(good) if "Brompton" in prompt else "no JSON"
        return LLMResult(text=text, model_id="stub", cost_eur=0.00093, cost_usd=0.001)


def test_a_failed_paragraph_is_paid_counted_and_read_again(
    run: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def no_wait(_seconds: float) -> None:
        return None

    monkeypatch.setattr("record_demo_readings.asyncio.sleep", no_wait)
    inner = _Paid()
    llm = SpendLimitedLLM(inner, limit_usd=1.0, on_preflight=None)
    path = tmp_path / "readings.jsonl"
    texts = {"a": "Chat session. On 2023-05-20 I bought a Brompton.", "b": "Chat session. Hm."}
    asyncio.run(run.read_missing(llm, texts, path, concurrency=1))
    # The shipped reader's prompt, and nothing of the harness's own.
    assert paragraph_prompt(texts["a"]) in inner.prompts
    readings = load_readings(path)
    assert readings["a"]["concepts"][0]["label"] == "Brompton" and not readings["b"]
    # One attempt at the first, three at the second.
    assert run.reading_usd(path, {"a"}) == pytest.approx(0.001)
    assert run.reading_usd(path, {"a", "b"}) == pytest.approx(0.004)


def test_the_registered_stop_rules(run: ModuleType) -> None:
    def reasons(usd: float, failed: int) -> list[str]:
        return list(run.stop_reasons(usd_per_paragraph=usd, failed=failed, paragraphs=569))

    assert reasons(0.00144, 28) == []
    assert len(reasons(0.00145, 29)) == 2


def test_the_pilot_is_the_first_answerable_questions_of_each_type(run: ModuleType) -> None:
    def history(n: int, question_type: str, *, unanswerable: bool = False) -> HistoryQuestion:
        question = QAQuestion(
            qid=f"{question_type}-{n}",
            question="?",
            answer="",
            gold_idxs=set(),
            question_type=question_type,
        )
        return HistoryQuestion(question, [], "?", [], unanswerable=unanswerable)

    rows = [history(n, t, unanswerable=n == 0) for n in range(9) for t in reversed(run.PILOT)]
    got = [h.question.qid for h in run.pilot_of(rows)]
    assert got == [
        *(f"knowledge-update-{n}" for n in (1, 2, 3, 4)),
        *(f"temporal-reasoning-{n}" for n in (1, 2, 3)),
        *(f"multi-session-{n}" for n in (1, 2, 3)),
    ]


def test_a_day_is_found_in_digits_and_in_words(run: ModuleType) -> None:
    text = "On 2023-05-05 (Friday) at 20:21, the user said: hello"
    assert run.spellings_of_day(text) == ("2023-05-05", "may 5")
