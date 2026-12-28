#!/usr/bin/env python
"""What measuring LongMemEval would read, and what that would cost (PHX-1152).

    scripts/mesh_longmemeval_count.py --data data/raw/longmemeval/longmemeval_s_cleaned.json

No model, no network, no money. Counts the paragraphs of every history as the
adapter builds them (`theogony.mesh.eval.longmemeval`) and prices them at
DeepSeek's published rates. Counted: the questions, the paragraphs, their
characters, the whole-history prompts. Estimated: how long a reading is (a fit
on PHX-1144's 6,946 readings, within 6% of each of its two bills) and how long the mesh's
material is (`--typed-chars`, `--sources-chars`: PHX-1150's typed Constellation,
and that with five of these paragraphs).

A chat paragraph may yield a shorter reading than an encyclopaedia paragraph of
its length; the registered pilot measures that before the rest is paid for. It
did (2026-12-28): 0.91 times this estimate per paragraph.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from theogony.agents.llm_deepseek import price_row
from theogony.mesh.eval.longmemeval import (
    MEASURED_TYPES,
    HistoryQuestion,
    history_job,
    load_histories,
)
from theogony.mesh.eval.qa_mesh import paragraph_of
from theogony.mesh.ingestion.kadmos_v2 import SYSTEM_PROMPT, paragraph_prompt

# PHX-1144's two reads (deepseek-chat, 2026-11-30 and 12-01): a paragraph of n
# characters gave a reading of 86.7 * n^0.612 characters of JSON, and the bill
# is met within 6% at 0.24 output tokens per character of it.
READING_SCALE, READING_POWER = 86.7, 0.612
TOKENS_PER_READING_CHAR = 0.24
# DeepSeek's own rule of thumb for English text.
TOKENS_PER_CHAR = 0.3
ANSWER_TOKENS = 12  # "the shortest span"; the cap is 48
JUDGE_CHARS, JUDGE_TOKENS = 900, 3


class CostCount(BaseModel):
    """One selection of questions, counted and priced in USD (off-peak, peak)."""

    model_config = ConfigDict(extra="forbid")

    types: list[str]
    questions: int
    unanswerable: int
    paragraphs: int
    paragraph_chars: int
    reading_usd: tuple[float, float]
    answering_usd: tuple[float, float]
    judging_usd: tuple[float, float]
    total_usd: tuple[float, float]


def reading_tokens(chars: int) -> float:
    """Output tokens of the reading of a paragraph of ``chars`` characters."""
    return float(READING_SCALE * chars**READING_POWER * TOKENS_PER_READING_CHAR)


def count_cost(
    histories: Sequence[HistoryQuestion],
    *,
    model: str,
    typed_chars: int,
    sources_chars: int,
) -> CostCount:
    """Six arms: closed book, the typed Constellation, the same with sources,
    passages at each of their lengths, and the whole history."""
    row = price_row(model)
    lengths = [len(paragraph_of(p)) for h in histories for p in h.passages]
    prompt_chars = sum(lengths) + len(lengths) * len(paragraph_prompt(""))
    arm_chars = sum(
        2 * typed_chars + 2 * sources_chars + len(history_job(h).prompt) for h in histories
    )
    arms = 6

    def usd(rate: int, fresh: float, cached: float, out: float) -> float:
        return (
            fresh * row["cache_miss"][rate]
            + cached * row["cache_hit"][rate]
            + out * row["output"][rate]
        ) / 1_000_000

    def both(fresh: float, cached: float, out: float) -> tuple[float, float]:
        return round(usd(0, fresh, cached, out), 2), round(usd(1, fresh, cached, out), 2)

    reading = both(
        prompt_chars * TOKENS_PER_CHAR,
        len(lengths) * len(SYSTEM_PROMPT) * TOKENS_PER_CHAR,
        sum(reading_tokens(n) for n in lengths),
    )
    answering = both(arm_chars * TOKENS_PER_CHAR, 0.0, len(histories) * arms * ANSWER_TOKENS)
    judging = both(
        len(histories) * arms * JUDGE_CHARS * TOKENS_PER_CHAR,
        0.0,
        len(histories) * arms * JUDGE_TOKENS,
    )
    return CostCount(
        types=sorted({str(h.question.question_type) for h in histories}),
        questions=len(histories),
        unanswerable=sum(h.unanswerable for h in histories),
        paragraphs=len(lengths),
        paragraph_chars=sum(lengths),
        reading_usd=reading,
        answering_usd=answering,
        judging_usd=judging,
        total_usd=(
            round(reading[0] + answering[0] + judging[0], 2),
            round(reading[1] + answering[1] + judging[1], 2),
        ),
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--model", default="deepseek-chat")
    ap.add_argument("--typed-chars", type=int, default=5400)
    ap.add_argument("--sources-chars", type=int, default=11200)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    histories = load_histories(args.data)
    selections = [list(MEASURED_TYPES), *([t] for t in MEASURED_TYPES)]
    counts = [
        count_cost(
            [h for h in histories if h.question.question_type in types],
            model=args.model,
            typed_chars=args.typed_chars,
            sources_chars=args.sources_chars,
        )
        for types in selections
    ]
    print(
        f"{'types':42s} {'quest.':>6s} {'parag.':>7s} {'reading':>14s} "
        f"{'answering':>12s} {'total USD':>14s}   (off-peak / peak)"
    )
    for c in counts:
        name = "all three" if len(c.types) > 1 else c.types[0]
        print(
            f"{name:42s} {c.questions:6d} {c.paragraphs:7d} "
            f"{c.reading_usd[0]:6.2f} / {c.reading_usd[1]:5.2f} "
            f"{c.answering_usd[0]:5.2f} / {c.answering_usd[1]:4.2f} "
            f"{c.total_usd[0]:6.2f} / {c.total_usd[1]:5.2f}"
        )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps([c.model_dump() for c in counts], indent=1), "utf-8")
        print(f"written: {args.out}")


if __name__ == "__main__":
    main()
