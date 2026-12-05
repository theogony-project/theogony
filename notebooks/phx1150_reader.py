#!/usr/bin/env python
"""PHX-1150: answer exported prompts with a pinned open-weights model, greedy.

    python notebooks/phx1150_reader.py --jobs qa_jobs_2wikimultihopqa.jsonl.gz \
        --out 2wikimultihopqa_A.jsonl.gz --model Qwen/Qwen2.5-7B-Instruct \
        --revision a09a35458c702b33eeacc393d103063234e8bc28 [--order-seed 1150] [--label A]

Reads a file `scripts/mesh_qa_constellation.py --export-jobs` wrote, answers
every prompt once with vLLM at temperature 0, and writes each answer beside its
prompt's hash. `scripts/mesh_qa_constellation.py --answers-from` builds the
prompts again from the mesh and scores only answers whose hash matches.

Imports nothing from the project, so it runs wherever vLLM is installed (a Colab
GPU, notebooks/phx1150_open_reader.ipynb). The prompt hash below must stay the
project's `theogony.mesh.eval.qa_mesh.prompt_sha256`; a test holds the two
together.

`--order-seed` hands the prompts to the engine in a shuffled order, so a second
pass on a fresh engine measures how much the batching alone moves the answers
(PHX-1150's R1). The answers are written in the file's order either way.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import platform
import random
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ANSWERS_KIND = "theogony.qa_answers"
JOBS_KIND = "theogony.qa_jobs"


def prompt_sha256(system: str, prompt: str) -> str:
    """The project's prompt hash (`qa_mesh.prompt_sha256`), kept identical."""
    blob = json.dumps([system, prompt], ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def read_jobs(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        lines = [json.loads(line) for line in fh if line.strip()]
    if not lines or lines[0].get("kind") != JOBS_KIND:
        raise SystemExit(f"{path}: not a file of prompts (--export-jobs)")
    header, jobs = lines[0], lines[1:]
    if header.get("jobs") != len(jobs):
        raise SystemExit(
            f"{path}: the header counts {header.get('jobs')} prompts, the file holds {len(jobs)}"
        )
    broken = [j for j in jobs if prompt_sha256(j["system"], j["prompt"]) != j["sha256"]]
    if broken:
        raise SystemExit(
            f"{path}: {len(broken)} prompts do not match their hash; the file is damaged"
        )
    return header, jobs


def write_answers(path: Path, header: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    """Gzipped JSON lines, header first, with no time or name in the gzip header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz:
        for line in [header, *rows]:
            gz.write((json.dumps(line, ensure_ascii=False) + "\n").encode("utf-8"))
    tmp.replace(path)  # a file that exists is complete


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--revision", required=True, help="the model's commit on the Hub, pinned")
    ap.add_argument("--order-seed", type=int, default=None, help="shuffle the engine's order")
    ap.add_argument("--label", default="", help="the pass's name in the sitting, e.g. A or B")
    ap.add_argument("--max-model-len", type=int, default=16384)
    ap.add_argument("--max-tokens", type=int, default=48, help="the harness's max_output_tokens")
    ap.add_argument("--gpu-memory-utilization", type=float, default=0.90)
    ap.add_argument(
        "--max-num-seqs",
        type=int,
        default=None,
        help="sequences per batch; vLLM's default if unset",
    )
    args = ap.parse_args()
    if args.out.exists():
        print(f"{args.out} exists; this pass is done")
        return

    header, jobs = read_jobs(args.jobs)
    jobs_sha = hashlib.sha256(args.jobs.read_bytes()).hexdigest()
    order = list(range(len(jobs)))
    if args.order_seed is not None:
        random.Random(args.order_seed).shuffle(order)

    import torch
    import vllm
    from vllm import LLM, SamplingParams

    engine: dict[str, Any] = {
        "model": args.model,
        "revision": args.revision,
        "tokenizer_revision": args.revision,
        "dtype": "bfloat16",
        "seed": 0,
        "max_model_len": args.max_model_len,
        "gpu_memory_utilization": args.gpu_memory_utilization,
        # The prompts share only the system prompt; a prefix cache would make
        # what is computed depend on what ran before (R1 measures the batching).
        "enable_prefix_caching": False,
        # The model's own generation_config.json samples (temperature 0.7,
        # repetition penalty 1.05); the harness asks at temperature 0 and nothing else.
        "generation_config": "vllm",
    }
    if args.max_num_seqs is not None:
        engine["max_num_seqs"] = args.max_num_seqs
    llm = LLM(**engine)
    tokenizer = llm.get_tokenizer()
    conversations = [
        [{"role": "system", "content": j["system"]}, {"role": "user", "content": j["prompt"]}]
        for j in jobs
    ]
    lengths = [
        len(tokenizer.apply_chat_template(c, add_generation_prompt=True, tokenize=True))
        for c in conversations
    ]
    too_long = [i for i, n in enumerate(lengths) if n + args.max_tokens > args.max_model_len]
    if too_long:
        worst = max(lengths)
        raise SystemExit(
            f"{len(too_long)} prompts do not fit {args.max_model_len} tokens with the answer "
            f"(longest {worst}); raise --max-model-len"
        )
    params = SamplingParams(
        temperature=0.0, max_tokens=args.max_tokens, repetition_penalty=1.0, seed=0
    )
    started = datetime.now(UTC)
    t = time.perf_counter()
    outputs = llm.chat([conversations[i] for i in order], sampling_params=params, use_tqdm=True)
    seconds = time.perf_counter() - t
    answers: dict[int, Any] = {i: out for i, out in zip(order, outputs, strict=True)}

    rows = []
    for i, job in enumerate(jobs):
        completion = answers[i].outputs[0]
        rows.append(
            {
                "qid": job["qid"],
                "arm": job["arm"],
                "sha256": job["sha256"],
                "answer": completion.text.strip(),
                "finish_reason": completion.finish_reason,
                "prompt_tokens": lengths[i],
            }
        )
    out_header = {
        "kind": ANSWERS_KIND,
        "label": args.label,
        "model": args.model,
        "revision": args.revision,
        "engine": "vllm",
        "engine_version": vllm.__version__,
        "engine_args": {k: v for k, v in engine.items() if k not in ("model", "revision")},
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(0),
        "python": platform.python_version(),
        "temperature": 0.0,
        "max_tokens": args.max_tokens,
        "order_seed": args.order_seed,
        "jobs_file": args.jobs.name,
        "jobs_sha256": jobs_sha,
        "jobs_header": {k: v for k, v in header.items() if k != "kind"},
        "prompt_tokens": {"max": max(lengths), "mean": sum(lengths) / len(lengths)},
        "started_at": started.isoformat(timespec="seconds"),
        "seconds": round(seconds, 1),
    }
    write_answers(args.out, out_header, rows)
    empty = sum(1 for r in rows if not r["answer"])
    cut = sum(1 for r in rows if r["finish_reason"] == "length")
    print(
        f"{len(rows)} answers in {seconds / 60:.1f} min on {out_header['gpu']} "
        f"({empty} empty, {cut} cut at {args.max_tokens} tokens) -> {args.out}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
