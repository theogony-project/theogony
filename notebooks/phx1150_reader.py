#!/usr/bin/env python
"""PHX-1150: answer exported prompts with a pinned open-weights model, greedy, one at a time.

    python notebooks/phx1150_reader.py --jobs qa_jobs_2wikimultihopqa.jsonl.gz \
        --out 2wikimultihopqa_A.jsonl.gz --model Qwen/Qwen2.5-3B-Instruct \
        --revision aa8e72537993ba99e69dfaafa59ed015b17504d1 --dtype float16 \
        [--order-seed 1150] [--label A]

Reads a file `scripts/mesh_qa_constellation.py --export-jobs` wrote and answers
every prompt once. It writes each answer beside its prompt's hash.
`scripts/mesh_qa_constellation.py --answers-from` builds the prompts again from
the mesh and scores only answers whose hash matches.

The reader uses the torch and transformers a Colab GPU runtime already has, so
there is nothing to install (notebooks/phx1150_open_reader.ipynb). It imports
nothing from the project. The prompt hash below must stay the project's
`theogony.mesh.eval.qa_mesh.prompt_sha256`; a test holds the two together.

How each prompt is answered:
- **One prompt at a time, with no padding and no batch.** An answer depends on
  its own prompt alone, never on which other prompts ran beside it.
- **Greedy decoding by argmax over the model's logits**, written out here.
  No sampling configuration is involved. The model's own
  generation_config.json, which samples at temperature 0.7 with a repetition
  penalty of 1.05, never applies.
- **At most 48 answer tokens**, the harness's max_output_tokens. Decoding stops
  at the model's end tokens.
- **In the precision `--dtype` names.** A T4 has no bfloat16, so a model there
  runs in float16. A float16 overflow gives non-finite logits, and argmax over
  them picks a token anyway. The reader therefore stops at the first
  non-finite logit, rather than writing what the overflow chose.

Every answer is appended to a partial file as it is made. A pass that was cut
off resumes where it stopped, and the answers it already has are not redone.

`--order-seed` answers the prompts in a shuffled order. A second pass in a fresh
process then shows whether anything but the prompt moves an answer (PHX-1150's
R1). The answers are written in the file's order either way.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import inspect
import json
import os
import platform
import random
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ANSWERS_KIND = "theogony.qa_answers"
JOBS_KIND = "theogony.qa_jobs"
FLUSH_EVERY = 25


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
        raise SystemExit(f"{path}: {len(broken)} prompts do not match their hash; damaged")
    return header, jobs


def write_answers(path: Path, header: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    """Gzipped JSON lines, header first, with no time or name in the gzip header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz:
        for line in [header, *rows]:
            gz.write((json.dumps(line, ensure_ascii=False) + "\n").encode("utf-8"))
    tmp.replace(path)  # a file that exists is complete


def read_partial(path: Path, jobs: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    """The answers a cut-off pass already made, by prompt index.

    A torn last line is dropped. A row that does not name its prompt's question,
    arm and hash stops the pass rather than being kept.
    """
    done: dict[int, dict[str, Any]] = {}
    if not path.exists():
        return done
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    for n, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            if n >= len(lines) - 2:  # the line a disconnect cut
                continue
            raise SystemExit(f"{path}: line {n + 1} is not JSON") from None
        job = jobs[row["i"]]
        if (row["qid"], row["arm"], row["sha256"]) != (job["qid"], job["arm"], job["sha256"]):
            raise SystemExit(f"{path}: row {n + 1} answers another prompt than index {row['i']}")
        done[row["i"]] = row
    return done


def run_pass(
    jobs: list[dict[str, Any]],
    order: list[int],
    answer_one: Callable[[dict[str, Any]], tuple[str, str, int]],
    partial: Path,
    env: str,
    progress: Callable[[int, int], None] | None = None,
) -> list[dict[str, Any]]:
    """Answer every prompt in `order`, appending each answer to `partial` as it is
    made, and return the rows in the file's order. Prompts the partial file
    already answers are skipped. `answer_one` returns (text, finish, prompt
    tokens); `env` names the GPU and the library versions that answered."""
    done = read_partial(partial, jobs)
    if done:
        print(f"resuming: {len(done)} of {len(jobs)} answers kept from {partial.name}")
    partial.parent.mkdir(parents=True, exist_ok=True)
    with open(partial, "a", encoding="utf-8") as fh:
        for n, i in enumerate(order):
            if i in done:
                continue
            job = jobs[i]
            text, finish, tokens = answer_one(job)
            row = {
                "i": i,
                "qid": job["qid"],
                "arm": job["arm"],
                "sha256": job["sha256"],
                "answer": text.strip(),
                "finish_reason": finish,
                "prompt_tokens": tokens,
                "env": env,
            }
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            done[i] = row
            if len(done) % FLUSH_EVERY == 0:
                fh.flush()
                os.fsync(fh.fileno())
            if progress is not None:
                progress(n + 1, len(order))
    return [done[i] for i in range(len(jobs))]


def _driver() -> str:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            check=True,
        )
        return out.stdout.strip().splitlines()[0]
    except (OSError, subprocess.CalledProcessError, IndexError):
        return "unknown"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--revision", required=True, help="the model's commit on the Hub, pinned")
    ap.add_argument("--order-seed", type=int, default=None, help="shuffle the order of answering")
    ap.add_argument("--label", default="", help="the pass's name in the sitting, e.g. A or B")
    ap.add_argument("--max-tokens", type=int, default=48, help="the harness's max_output_tokens")
    ap.add_argument(
        "--dtype",
        required=True,
        choices=("bfloat16", "float16", "float32"),
        help="the precision the model runs in; a T4 has no bfloat16",
    )
    ap.add_argument("--device", default="cuda", help="cpu or mps only to try the reader locally")
    ap.add_argument("--limit", type=int, default=0, help="first N prompts only, to try the reader")
    args = ap.parse_args()
    if args.out.exists():
        print(f"{args.out} exists; this pass is done")
        return

    header, jobs = read_jobs(args.jobs)
    jobs_sha = hashlib.sha256(args.jobs.read_bytes()).hexdigest()
    if args.limit:
        jobs = jobs[: args.limit]
    order = list(range(len(jobs)))
    if args.order_seed is not None:
        random.Random(args.order_seed).shuffle(order)

    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = args.device
    if device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("no CUDA device: Runtime -> Change runtime type -> L4 or A100 GPU")
    torch.use_deterministic_algorithms(True, warn_only=True)
    tokenizer = AutoTokenizer.from_pretrained(args.model, revision=args.revision)
    # transformers 4.56 renamed `torch_dtype` to `dtype`; the check below catches
    # a load in any other precision.
    dtype = getattr(torch, args.dtype)
    major, minor = (int(x) for x in transformers.__version__.split(".")[:2])
    dtype_kw = "dtype" if (major, minor) >= (4, 56) else "torch_dtype"
    model = AutoModelForCausalLM.from_pretrained(
        args.model, revision=args.revision, **{dtype_kw: dtype}
    ).to(device)
    model.eval()
    if next(model.parameters()).dtype != dtype:
        raise SystemExit(f"the model loaded as {next(model.parameters()).dtype}, not {dtype}")
    eos = model.generation_config.eos_token_id
    eos_ids = {int(e) for e in (eos if isinstance(eos, list) else [eos])}
    eos_ids.add(int(tokenizer.eos_token_id))
    keep = (
        {"logits_to_keep": 1}
        if "logits_to_keep" in inspect.signature(model.forward).parameters
        else {}
    )
    gpu = torch.cuda.get_device_name(0) if device == "cuda" else device
    env = f"{gpu} | torch {torch.__version__} | transformers {transformers.__version__}"

    def answer_one(job: dict[str, Any]) -> tuple[str, str, int]:
        messages = [
            {"role": "system", "content": job["system"]},
            {"role": "user", "content": job["prompt"]},
        ]
        text = tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        ids = tokenizer(text, add_special_tokens=False, return_tensors="pt")["input_ids"]
        ids = ids.to(device)
        tokens: list[int] = []
        finish = "length"
        with torch.inference_mode():
            out = model(input_ids=ids, use_cache=True, **keep)
            for _ in range(args.max_tokens):
                last = out.logits[0, -1]
                if not bool(torch.isfinite(last).all()):
                    raise SystemExit(
                        f"{job['qid']} {job['arm']}: non-finite logits in {args.dtype} after "
                        f"{len(tokens)} answer tokens; the answers so far are kept"
                    )
                nxt = int(torch.argmax(last).item())
                if nxt in eos_ids:
                    finish = "stop"
                    break
                tokens.append(nxt)
                step = torch.tensor([[nxt]], device=device)
                out = model(
                    input_ids=step, past_key_values=out.past_key_values, use_cache=True, **keep
                )
        answer = str(tokenizer.decode(tokens, skip_special_tokens=True))
        return answer, finish, int(ids.shape[1])

    started = datetime.now(UTC)
    t = time.perf_counter()

    def progress(n: int, total: int) -> None:
        if n % 200 == 0 or n == total:
            rate = n / max(time.perf_counter() - t, 1e-9)
            print(f"{n}/{total} prompts, {rate:.2f}/s", flush=True)

    partial = args.out.with_name(args.out.name + ".partial")
    rows = run_pass(jobs, order, answer_one, partial, env, progress)
    seconds = time.perf_counter() - t
    envs = sorted({r["env"] for r in rows})
    lengths = [r["prompt_tokens"] for r in rows]
    out_header = {
        "kind": ANSWERS_KIND,
        "label": args.label,
        # the reader that answered, so a pass is tied to the registered file
        "reader_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "model": args.model,
        "revision": args.revision,
        "engine": "transformers",
        "engine_version": transformers.__version__,
        "decoding": "argmax, one prompt at a time, no sampling configuration",
        "dtype": args.dtype,
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "device": device,
        "limit": args.limit or None,
        "driver": _driver(),
        # one GPU name, or every one a resumed pass ran on (R1 is undecided then)
        "gpu": gpu if len({e.split(" | ")[0] for e in envs}) == 1 else envs,
        "envs": envs,
        "python": platform.python_version(),
        "temperature": 0.0,
        "max_tokens": args.max_tokens,
        "order_seed": args.order_seed,
        "jobs_file": args.jobs.name,
        "jobs_sha256": jobs_sha,
        "jobs_header": {k: v for k, v in header.items() if k != "kind"},
        "prompt_tokens": {"max": max(lengths), "mean": sum(lengths) / len(lengths)},
        "started_at": started.isoformat(timespec="seconds"),
        "seconds_last_session": round(seconds, 1),
    }
    write_answers(args.out, out_header, [{k: v for k, v in r.items() if k != "i"} for r in rows])
    partial.unlink()
    empty = sum(1 for r in rows if not r["answer"])
    cut = sum(1 for r in rows if r["finish_reason"] == "length")
    print(
        f"{len(rows)} answers on {envs} ({empty} empty, {cut} cut at {args.max_tokens} tokens), "
        f"{seconds / 60:.1f} min in this session -> {args.out}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
