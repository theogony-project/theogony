#!/usr/bin/env python
"""Read LongMemEval histories and write the registered prompts (PHX-1152).

    THEOGONY_LLM__PROVIDER=deepseek THEOGONY_LLM__MODEL_ID=deepseek-chat \\
        python scripts/mesh_longmemeval_run.py --data longmemeval_s_cleaned.json \\
            --out data/run_reports/phx1152/pilot --pilot --spend-limit-usd 1

Two steps. **Read** (paid): one call per paragraph with the shipped reader's
prompt, appended to `--readings` as it is made, so a run that stops resumes and
a second run pays only for what is missing. **Build** (free): per history a mesh
from those readings, the six prompts of `history_jobs`, and the mesh deleted.

It asks no question of any model. Answering and judging are the ticket's third
stage and are not built.

`--pilot` takes the ten histories the ticket names and judges its two stop
rules; the exit code is 1 when either says stop.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import shutil
import sys
import time
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict
from record_demo_readings import read_one

from theogony.agents.factory import build_named_llm
from theogony.agents.llm_deepseek import is_peak
from theogony.agents.spend import run_paid
from theogony.config.settings import Settings
from theogony.mesh.eval.longmemeval import (
    TYPED_ARM,
    HistoryQuestion,
    history_jobs,
    load_histories,
    shown_passages,
)
from theogony.mesh.eval.qa_mesh import (
    ingest_cached_readings,
    load_readings,
    paragraph_of,
    reading_key,
    unit_rows,
    write_jobs,
)
from theogony.mesh.retrieval.retrieve import retrieve
from theogony.mesh.runtime.oneiros_tick import MeshRuntime
from theogony.mesh.seeds.wikidata5m.embedder import BGESmallEnEmbedder

# The registration's pilot: the first answerable questions of each type, in the
# file's order, and what stops the measurement after it.
PILOT = {"knowledge-update": 4, "temporal-reasoning": 3, "multi-session": 3}
STOP_USD_PER_PARAGRAPH = 0.00144
STOP_FAILED_SHARE = 0.05

EUR_PER_USD = 0.93  # what the provider converts its bill with
COMPACT_EVERY = 10  # 56 s per history against 126 at the default of 200
_USER = {"user", "the user"}
_DATE = re.compile(
    r"\d{4}-\d{2}-\d{2}|\b(?:january|february|march|april|may|june|july|august|september"
    r"|october|november|december)\s+\d{1,2}\b",
    re.IGNORECASE,
)


class ArmPrompt(BaseModel):
    """What one arm's prompt holds, counted before any answer."""

    model_config = ConfigDict(extra="forbid")

    prompt_chars: int
    paragraphs_shown: int
    evidence_held: bool
    gold_in_context: bool


class HistoryBuild(BaseModel):
    """One history read into a mesh and turned into prompts."""

    model_config = ConfigDict(extra="forbid")

    qid: str
    question_type: str
    gold_is_span: bool
    paragraphs: int
    unread: int
    nodes: int
    edges: int
    supersedes_edges: int
    contradicts_edges: int
    #: Of the edges the Constellation carries, the share with "the user" at an end.
    constellation_edges: int
    user_edge_share: float
    #: In the typed material: any date, and the date of an evidence session.
    typed_has_date: bool
    typed_has_evidence_date: bool
    arms: dict[str, ArmPrompt]
    seconds: float


class RunReport(BaseModel):
    """The reading and building of a set of histories."""

    model_config = ConfigDict(extra="forbid")

    recorded_at: datetime
    model: str
    served_by: str
    questions: int
    paragraphs: int
    paragraph_chars: int
    failed_paragraphs: int
    #: Over every row of these paragraphs in the readings file, failed ones and
    #: earlier runs included.
    reading_usd: float
    usd_per_paragraph: float
    #: What this run's limiter counted: timeouts at their worst case, the probe.
    spent_usd: float
    stop: list[str]
    concepts: int
    relations: int
    relation_kinds: dict[str, int]
    histories: list[HistoryBuild]


def pilot_of(histories: Sequence[HistoryQuestion]) -> list[HistoryQuestion]:
    out: list[HistoryQuestion] = []
    for question_type, count in PILOT.items():
        mine = [
            h for h in histories if h.question.question_type == question_type and not h.unanswerable
        ]
        out += mine[:count]
    return out


def stop_reasons(*, usd_per_paragraph: float, failed: int, paragraphs: int) -> list[str]:
    """The registered rules, each with the figure that tripped it."""
    reasons = []
    if usd_per_paragraph > STOP_USD_PER_PARAGRAPH:
        reasons.append(
            f"a paragraph cost {usd_per_paragraph:.5f} USD, more than {STOP_USD_PER_PARAGRAPH}"
        )
    if failed > STOP_FAILED_SHARE * paragraphs:
        reasons.append(f"{failed} of {paragraphs} paragraphs could not be read, more than 5%")
    return reasons


def spellings_of_day(paragraph: str) -> tuple[str, str]:
    """The date a paragraph opens with ("On 2023-05-25 ..."), as digits and in words."""
    day = date.fromisoformat(paragraph[3:13])
    return day.isoformat(), f"{day:%B} {day.day}".lower()


async def read_missing(llm: Any, texts: dict[str, str], path: Path, *, concurrency: int) -> None:
    """Read each paragraph of ``texts`` (key -> paragraph) and append its row.

    A paragraph that could not be read gets a row too, with no reading and what
    the attempts cost: `load_readings` leaves it a miss and a rerun tries again.
    """
    semaphore = asyncio.Semaphore(max(1, concurrency))
    started, done = time.perf_counter(), 0
    path.parent.mkdir(parents=True, exist_ok=True)

    async def one(key: str, paragraph: str) -> None:
        nonlocal done
        async with semaphore:
            reading, model, cost_eur = await read_one(llm, paragraph)
        row = {"key": key, "model_id": model, "cost_eur": cost_eur, "reading": reading}
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        done += 1
        if done % 50 == 0 or done == len(texts):
            seconds = time.perf_counter() - started
            print(f"  read {done}/{len(texts)}  {seconds:.0f} s  {llm.summary()}", flush=True)

    await asyncio.gather(*(one(k, p) for k, p in texts.items()))


def reading_usd(path: Path, keys: set[str]) -> float:
    """What the rows of ``keys`` cost, every attempt at them counted."""
    rows = (json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip())
    return sum(float(r["cost_eur"]) for r in rows if r["key"] in keys) / EUR_PER_USD


def build_history(history: HistoryQuestion, readings: dict[str, Any], out: Path) -> HistoryBuild:
    """The mesh of one history, its prompts under ``out``, and the mesh gone again."""
    started = time.perf_counter()
    qid = history.question.qid
    root = out / "mesh" / qid
    shutil.rmtree(root, ignore_errors=True)  # left by a build that was cut off
    embedder = BGESmallEnEmbedder()
    vectors = asyncio.run(
        embedder.embed_many(
            [*(paragraph_of(p) for p in history.passages), history.bare_question], batch_size=64
        )
    )
    passage_vectors, query = unit_rows(np.asarray(vectors[:-1], dtype=np.float32)), vectors[-1]
    runtime = MeshRuntime.open(root)
    try:
        replay = asyncio.run(
            ingest_cached_readings(
                runtime,
                history.passages,
                readings,
                source_identifier=qid,
                title="Chat history",
                compact_every=COMPACT_EVERY,
            )
        )
        jobs = history_jobs(history, runtime, passage_vectors, query)
        kinds = Counter(e.relation_kind for e in runtime.edges.load_all_edges())
        # The retrieval `history_jobs` made, for the edges behind the text.
        constellation = retrieve(
            runtime, query, query=history.question.question, record_firing=False
        ).constellation
        nodes = runtime.nodes.consolidated_count()
    finally:
        shutil.rmtree(root, ignore_errors=True)
    ends = [
        {n.split(" — ")[0].strip().lower() for n in (e.source_name, e.target_name)}
        for e in constellation.edges
    ]
    typed = next(j for j in jobs if j.result.arm == TYPED_ARM)
    material = typed.prompt.rsplit("\n\nQuestion: ", 1)[0]
    days = {
        spelling
        for i in history.question.gold_idxs
        for spelling in spellings_of_day(history.passages[i].text)
    }
    build = HistoryBuild(
        qid=qid,
        question_type=str(history.question.question_type),
        gold_is_span=history.gold_is_span,
        paragraphs=len(history.passages),
        unread=replay.misses,
        nodes=nodes,
        edges=sum(kinds.values()),
        supersedes_edges=kinds["supersedes"],
        contradicts_edges=kinds["contradicts"],
        constellation_edges=len(ends),
        user_edge_share=sum(bool(e & _USER) for e in ends) / max(1, len(ends)),
        typed_has_date=bool(_DATE.search(material)),
        typed_has_evidence_date=any(day in material.lower() for day in days),
        arms={
            job.result.arm: ArmPrompt(
                prompt_chars=len(job.prompt),
                paragraphs_shown=len(shown := shown_passages(history, job)),
                evidence_held=history.evidence_held(shown),
                gold_in_context=job.result.gold_in_context,
            )
            for job in jobs
        },
        seconds=round(time.perf_counter() - started, 1),
    )
    write_jobs(out / "prompts" / f"{qid}.jsonl.gz", {"qid": qid}, jobs)
    return build


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--readings", type=Path, help="default: kadmos_readings.jsonl beside --data")
    ap.add_argument("--pilot", action="store_true", help="the ten histories of the registration")
    ap.add_argument("--concurrency", type=int, default=16, help="paragraphs read at a time")
    ap.add_argument("--workers", type=int, default=2, help="histories built at a time")
    ap.add_argument(
        "--spend-limit-usd",
        type=float,
        default=None,
        help="the most this run may spend; default THEOGONY_LLM__SPEND_LIMIT_USD or 5 (PHX-1124)",
    )
    args = ap.parse_args()

    histories = load_histories(args.data)
    if args.pilot:
        histories = pilot_of(histories)
    path = args.readings or args.data.with_name("kadmos_readings.jsonl")
    texts = {reading_key(p.text): paragraph_of(p) for h in histories for p in h.passages}
    readings = load_readings(path) if path.exists() else {}
    missing = {k: t for k, t in texts.items() if not readings.get(k)}
    print(f"{len(histories)} histories, {len(texts)} paragraphs, {len(missing)} to read")

    settings = Settings()
    llm = build_named_llm(settings, spend_limit_usd=args.spend_limit_usd)
    if missing:
        if is_peak(datetime.now(UTC)):
            sys.exit("DeepSeek bills double now (01-04 and 06-10 UTC, Mon-Fri); run it off-peak")
        run_paid(llm, lambda: read_missing(llm, missing, path, concurrency=args.concurrency))
        readings = load_readings(path)
    failed = sum(not readings.get(k) for k in texts)
    usd = reading_usd(path, set(texts))
    stop = stop_reasons(usd_per_paragraph=usd / len(texts), failed=failed, paragraphs=len(texts))

    builds: list[HistoryBuild] = []
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as pool:
        mine = [
            {k: readings[k] for p in h.passages if readings.get(k := reading_key(p.text))}
            for h in histories
        ]
        for build in pool.map(build_history, histories, mine, [args.out] * len(histories)):
            builds.append(build)
            print(
                f"  built {build.qid}  {build.paragraphs} paragraphs  {build.seconds} s", flush=True
            )

    read = [readings[k] for k in texts if readings.get(k)]
    report = RunReport(
        recorded_at=datetime.now(UTC),
        model=llm.model_id,
        served_by=llm.preflight.served_model_id if llm.preflight else "",
        questions=len(histories),
        paragraphs=len(texts),
        paragraph_chars=sum(map(len, texts.values())),
        failed_paragraphs=failed,
        reading_usd=round(usd, 4),
        usd_per_paragraph=round(usd / len(texts), 6),
        spent_usd=round(llm.spent_usd, 4),
        stop=stop,
        concepts=sum(len(r["concepts"]) for r in read),
        relations=sum(len(r["relations"]) for r in read),
        relation_kinds=dict(
            Counter(str(x.get("relation_kind")) for r in read for x in r["relations"]).most_common()
        ),
        histories=builds,
    )
    target = args.out / "report.json"
    target.write_text(report.model_dump_json(indent=1), "utf-8")
    print(f"{usd:.4f} USD, {usd / len(texts):.5f} per paragraph, {failed} unread -> {target}")
    print("STOP: " + "; ".join(stop) if stop else "neither stop rule is met")
    sys.exit(1 if stop else 0)


if __name__ == "__main__":
    main()
