"""PHX-1123: every measurement and recording builds the provider its settings name.

The project's default provider falls back to another model when a call fails.
In a measurement that answers under the wrong name: four answer runs handed
10,732 failed deepseek-chat calls to claude-sonnet-4-6 while their files named
deepseek-chat. These scripts must build their provider with `build_named_llm`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

MEASUREMENTS = (
    "scripts/mesh_qa_constellation.py",
    "scripts/mesh_qa_answers.py",
    "scripts/mesh_corpus_answers.py",
    "scripts/mesh_mention_audit.py",
    "scripts/mesh_qa_kadmos.py",
    "scripts/record_demo_readings.py",
    # PHX-1126
    "scripts/mesh_contradictions.py",
    "scripts/mesh_consolidate.py",
    "scripts/mesh_emergent_judge.py",
    "scripts/mesh_longmemeval_run.py",
)

# What a script that calls a paid model contains: the project's provider
# builders, or an SDK client of its own.
_PAID_CALL_MARKERS = (
    "build_llm_from_settings(",
    "build_named_llm(",
    "anthropic.Anthropic(",
    "AsyncAnthropic(",
    "OpenAI(",
    "AsyncOpenAI(",
)


# Scripts that call a paid model through a CLI command in a subprocess; each
# must pass the limit through (PHX-1126).
DRIVES_PAID_CLI = ("scripts/build_founding_mesh.py",)
_PAID_CLI = re.compile(r'"theogony",\s*"(?:mesh",\s*"ingest|ingest|kadmos)"')


def test_every_script_that_drives_a_paid_command_is_listed_and_passes_the_limit() -> None:
    drives = {
        f"scripts/{path.name}"
        for path in sorted((ROOT / "scripts").glob("*.py"))
        if _PAID_CLI.search(path.read_text(encoding="utf-8"))
    }
    assert drives == set(DRIVES_PAID_CLI), sorted(drives ^ set(DRIVES_PAID_CLI))
    for path in DRIVES_PAID_CLI:
        assert '"--spend-limit-usd"' in (ROOT / path).read_text(encoding="utf-8"), path


def test_every_script_that_calls_a_paid_model_is_listed() -> None:
    """PHX-1126: the list above is checked against the scripts, so a new paid
    script cannot be left out of it by hand."""
    paid = {
        f"scripts/{path.name}"
        for path in sorted((ROOT / "scripts").glob("*.py"))
        if any(marker in path.read_text(encoding="utf-8") for marker in _PAID_CALL_MARKERS)
    }
    assert paid == set(MEASUREMENTS), {
        "calls a paid model, not listed": sorted(paid - set(MEASUREMENTS)),
        "listed, calls none": sorted(set(MEASUREMENTS) - paid),
    }


@pytest.mark.parametrize("path", MEASUREMENTS)
def test_a_measurement_builds_its_provider_without_the_fallback(path: str) -> None:
    text = (ROOT / path).read_text(encoding="utf-8")
    assert "build_named_llm(settings" in text, path
    assert "build_llm_from_settings(" not in text, f"{path} would fall back to another model"


@pytest.mark.parametrize("path", MEASUREMENTS)
def test_a_measurement_states_its_spend_limit_and_asks_before_it_spends(path: str) -> None:
    """PHX-1124: every paid run takes a limit and runs the preflight first."""
    text = (ROOT / path).read_text(encoding="utf-8")
    assert "spend_limit_usd=args.spend_limit_usd" in text, path
    assert '"--spend-limit-usd"' in text, path
    # The limiter runs the preflight at the first paid call; the script must end
    # on a stop instead of carrying on (run_paid does both).
    assert "run_paid(" in text or "except RunMustStop" in text, f"{path} would carry on past a stop"


@pytest.mark.parametrize("path", ("scripts/mesh_qa_constellation.py", "scripts/mesh_qa_answers.py"))
def test_an_answer_harness_writes_who_answered(path: str) -> None:
    text = (ROOT / path).read_text(encoding="utf-8")
    assert '"answered_by":' in text and '"model": r.model' in text, path


# The modules in src/ that build a provider, and why each one keeps the
# fallback or takes a limit (PHX-1136). A new one must be added here and carry
# its reason at the call, so it cannot be left out by hand.
SRC_PROVIDER_BUILDS = (
    "src/theogony/api/app.py",
    "src/theogony/cli.py",
    "src/theogony/cockpit/explorer.py",
    "src/theogony/cockpit/growth_stream.py",
    "src/theogony/cockpit/operator_tick.py",
    "src/theogony/cockpit/router.py",
    "src/theogony/cockpit/standalone_app.py",
    "src/theogony/curiosity/argus_wiring.py",
    "src/theogony/mcp/server.py",
    "src/theogony/mesh/cli.py",
    "src/theogony/retrieval/pipeline.py",
)


def test_every_module_in_src_that_builds_a_provider_says_why() -> None:
    """PHX-1136: each call that builds the configured provider is either behind
    a limit (build_named_llm) or carries its reason (PHX-1126 / PHX-1136)."""
    builds = {
        str(path.relative_to(ROOT))
        for path in sorted((ROOT / "src" / "theogony").rglob("*.py"))
        if path.name != "factory.py"
        and any(
            marker in path.read_text(encoding="utf-8")
            for marker in ("build_llm_from_settings(", "build_llm_or_offline(")
        )
    }
    assert builds == set(SRC_PROVIDER_BUILDS), sorted(builds ^ set(SRC_PROVIDER_BUILDS))
    for path in SRC_PROVIDER_BUILDS:
        text = (ROOT / path).read_text(encoding="utf-8")
        for line_no, line in enumerate(text.splitlines(), 1):
            if "build_llm_from_settings(" in line or "build_llm_or_offline(" in line:
                if line.lstrip().startswith(("#", "def ", '"', "``")) or "import" in line:
                    continue
                context = "\n".join(text.splitlines()[max(0, line_no - 12) : line_no])
                assert (
                    "PHX-1136" in context or "PHX-1126" in context or "spend_limit_usd" in context
                ), f"{path}:{line_no} gives no reason"


def test_the_corpus_readers_take_the_limit() -> None:
    text = (ROOT / "src/theogony/cli.py").read_text(encoding="utf-8")
    for core in ("async def _run_kadmos_read(", "async def _run_kadmos_crawl("):
        body = text.split(core, 1)[1].split("\nasync def ", 1)[0]
        assert "_corpus_llm(settings, spend_limit_usd" in body, core
        assert "_end_corpus_run(limited" in body, core
