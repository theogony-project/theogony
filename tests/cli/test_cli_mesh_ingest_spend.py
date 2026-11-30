"""PHX-1126: `theogony mesh ingest --spend-limit-usd` reads with the named
model behind the limit; without it the read keeps the configured provider."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from theogony.cli import app
from theogony.mesh import cli as mesh_cli


def test_the_limit_flag_builds_the_named_model_and_its_absence_the_configured_one(
    cli_runner: CliRunner, cli_data_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    built: list[str] = []
    readers: list[object] = []

    class Recorder:
        def __init__(self, *args: object, **kwargs: object) -> None:
            readers.append(kwargs.get("llm"))
            self.failure_report = None
            self.failure_report_path = None

        async def read_text(self, **kwargs: object) -> dict:
            raise RuntimeError("recorded")

    def named(settings: object, *, spend_limit_usd: float | None = None) -> str:
        built.append(f"named {spend_limit_usd}")
        return "named-llm"

    def configured(settings: object) -> str:
        built.append("configured")
        return "configured-llm"

    monkeypatch.setattr(mesh_cli, "MeshParagraphReader", Recorder)
    monkeypatch.setattr(mesh_cli, "build_named_llm", named)
    monkeypatch.setattr(mesh_cli, "build_llm_from_settings", configured)
    text = tmp_path / "t.txt"
    text.write_text("Hesiod sang of the gods.\n", encoding="utf-8")
    base = ["mesh", "ingest", str(text), "--text-file", "--root", str(tmp_path / "mesh")]
    cli_runner.invoke(app, [*base, "--spend-limit-usd", "0.5"])
    cli_runner.invoke(app, base)
    assert built == ["named 0.5", "configured"]
    assert readers == ["named-llm", "configured-llm"]


def test_a_provider_the_limit_cannot_bound_is_refused_before_any_read(
    cli_runner: CliRunner, cli_data_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def named(settings: object, *, spend_limit_usd: float | None = None) -> str:
        raise ValueError("OpenAILLMProvider cannot price the most a call may cost")

    def no_reader(*args: object, **kwargs: object) -> None:
        raise AssertionError("no reader is built")

    monkeypatch.setattr(mesh_cli, "build_named_llm", named)
    monkeypatch.setattr(mesh_cli, "MeshParagraphReader", no_reader)
    text = tmp_path / "t.txt"
    text.write_text("Hesiod sang of the gods.\n", encoding="utf-8")
    result = cli_runner.invoke(
        app,
        [
            "mesh",
            "ingest",
            str(text),
            "--text-file",
            "--root",
            str(tmp_path / "m"),
            "--spend-limit-usd",
            "1",
        ],
    )
    assert result.exit_code == 1 and "cannot price" in result.output
