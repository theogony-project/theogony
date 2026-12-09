# A second reader: a pinned open-weights model on the record's prompts (PHX-1150)

> **Abstract.** *Question.* Every answer figure on 2Wiki and HotpotQA in the
> record was read by one model, deepseek-chat. The model behind that name has
> changed (PHX-1125), and asking it the same prompts twice moves the exact
> match of 23 to 35 questions (PHX-1145). Do the record's orderings of the
> arms hold for a second, pinned reader? And is that reader exact enough to
> measure changes of the material too small for DeepSeek?
>
> *Method.*
> - The harness exported the 4,000 prompts of each dataset (four arms, the
>   cached 1,000 questions, `retrieve()`'s defaults), each with its hash
>   and without the answer key.
> - Qwen2.5-3B-Instruct, at a pinned revision and in float16, answered them
>   on a Colab GPU, one prompt at a time, by argmax: pass A in file order,
>   pass B in a fresh process in a shuffled order.
> - DeepSeek answered the same prompts as pass D. Its run files were pinned
>   before A or B was scored.
> - The harness scored A and B against prompts it built again from the
>   meshes, and refused any answer whose prompt hash differed.
> - Four expectations were committed before any open pass ran.
>
> *Result.*
> - **(R1) The reader repeats itself exactly.** Under one GPU and one set of
>   libraries, A and B gave the same answer, character for character, to all
>   8,000 prompts; no exact match moved.
> - **(R2) The material lifts the second reader too.** Typed Constellation
>   against closed book: 34.5% against 22.5% on 2Wiki (202 / 82), and 27.5%
>   against 15.0% on HotpotQA (190 / 65). DeepSeek's closed book on the same
>   prompts: 34.4% and 34.0%.
> - **(R3) The arm order has the same sign for both readers.** The typed
>   Constellation is ahead of the passages on 2Wiki and behind them on
>   HotpotQA, and ahead of vector-only search on both. On HotpotQA against
>   vector-only search only the 3B tells the arms apart (p = 0.0034);
>   DeepSeek, as in the record, does not (p = 0.12).
> - **(R4) Finding, not reading, holds for both readers.** Where the typed
>   Constellation's material and the passages both hold the gold on the
>   questions that do not name their answer, the two arms are not told
>   apart: 17 / 16 on 2Wiki, and 51 / 70 on HotpotQA (p = 0.10).
> - **Verdicts.** All four expectations are met on both datasets.
>
> *Decision.* By the consequence written first, the open reader becomes the
> instrument for answer sittings whose material moves on few questions
> (PHX-1146, PHX-1148's check, PHX-1149). No default changes.
>
> *Limits.*
> - One sitting per reader. The second reader is a 3B model, whose unaided
>   prior sits 12 to 19 points below DeepSeek's.
> - Exactness is shown on one GPU and one set of library versions only.
> - The passes ran on an L4. The amendment had said a T4 was the only GPU
>   Colab assigns, and gave that as the reason for the smaller reader.

**Status:** 2026-12-09. PHX-1150 done.

## The registration

- **`eeda2b7`, 2026-12-05.** The expectations were committed before any pass ran.
- **Pass D, 2026-12-05.** It ran from that commit, 10:04 to 10:23 UTC. Its two run files' sha256 were committed in `e4795dc` before A or B was scored, and the verdicts refuse any other D file.
- **`ec8a9b2`, 2026-12-06: the amendment.** It was made before any pass of the open reader ran:
  - **The change.** The registration first named Qwen2.5-7B-Instruct in bfloat16 on an A100 or L4. Colab had been assigning this account only T4s (15 GB, no bfloat16), on which the 7B's 15 GB of weights do not fit. The reader became Qwen2.5-3B-Instruct in float16, the model PHX-1109 had already used.
  - **What it said about itself.** Nothing else changed, and DeepSeek's figures had already been seen when the change was made.
  - **Two clauses it added.** A pass that cannot finish is not made, and no other precision is substituted. If (R2) is met, both readers' closed-book figures are named beside the statement.
- **The pin.** The notebook pins the commit of its first run, and Colab's pin is `ec8a9b2`. Every answer file's header carries the registered reader hash (`9792f16d…`), model, revision, precision and prompt-file hash, and the verdicts check all of them.

**Instrument.**
- **Reader:** `notebooks/phx1150_reader.py`, sha256 `9792f16d7fe23ea90dc9df4666f92976b0a582e8e24054564d2402a7e0d9cc32`, with Qwen/Qwen2.5-3B-Instruct at revision `aa8e72537993ba99e69dfaafa59ed015b17504d1` (Qwen Research License, research and evaluation use) in float16.
- **Decoding:**
  - one prompt at a time, with no batch and no padding;
  - argmax over the logits for at most 48 answer tokens;
  - a stop at the first non-finite logit, which never fired.
- **Prompt files:** `qa_jobs_2wikimultihopqa.jsonl.gz` (`3d4062de…`) and `qa_jobs_hotpotqa.jsonl.gz` (`fdc640e2…`), exported on 2026-12-05 by the code committed as `fd78df6`. The export started from the working tree at 08:58:49 UTC, 2 min 47 s before that commit; the scoring at `8bec026`, whose `src/` is `fd78df6`'s, rebuilt every prompt to the exported hash.
- **Scoring:** a snapshot of `8bec026` (`data/run_reports/phx1150/code-8bec026`). Since the export, `src/` is unchanged, and `scripts/mesh_qa_constellation.py` gained only four lines: an import of `hashlib`, a comment, and two assignments that write the scored answer file's path and sha256 into the run file.

**The sitting.**
- **2026-12-06.** A T4 session pinned the commit and made no pass.
- **2026-12-08, 15:54 UTC.** Colab assigned an **L4**, and all four passes ran on it under one set of libraries: `NVIDIA L4 | torch 2.14.1+cu130 | transformers 5.24.1`, driver 580.82.07. The passes took 1,251 and 1,239 s on 2Wiki and 1,136 and 1,138 s on HotpotQA: about 3.2 and 3.5 prompts a second, 79 minutes in all.
- **No failures.** No answer was empty. Three HotpotQA answers reached the 48-token cap, the same three in A and B.
- **The scoring.** It ran on 2026-12-09 from 13:42 to 13:56 UTC.
- **Pass D.** 4,000 answers per dataset, none failed, all served by `deepseek-flash`, 0.25 USD per dataset.

## Exact match by arm

The material is the same for both readers, so the share of questions whose material holds the gold is one column.

| 2Wiki | gold in material | open reader (A = B) | deepseek-chat (D) |
|---|---:|---:|---:|
| closed_book | — | 22.5% | 34.4% |
| passages | 55.4% | 30.9% | 44.8% |
| vector_only | 54.6% | 28.1% | 45.8% |
| constellation_typed | 67.3% | **34.5%** | **52.1%** |

| HotpotQA | gold in material | open reader (A = B) | deepseek-chat (D) |
|---|---:|---:|---:|
| closed_book | — | 15.0% | 34.0% |
| passages | 75.5% | **36.6%** | **54.9%** |
| vector_only | 53.4% | 23.2% | 42.8% |
| constellation_typed | 50.5% | 27.5% | 45.0% |

## Verdicts

From `notebooks/phx1150_verdicts.py`, as registered. Pairs are written "better / worse" for the first arm named, with an exact two-sided sign test.

**(R1) The noise floor: met on both datasets.**
- On every arm of both datasets, the exact match of 0 questions differs between A and B. The bound was at most 5.
- The answer text is identical on 4,000 of 4,000 prompts per dataset.
- Both passes ran under one GPU and library set, as R1 requires.
- For comparison, re-asking deepseek-chat moved 23 to 35 answers (PHX-1145).

**(R2) The material against the prior: met on both datasets.**

| | typed | closed book | better / worse | p |
|---|---:|---:|---:|---:|
| 2Wiki | 34.5% | 22.5% | 202 / 82 | 7.5 × 10⁻¹³ |
| HotpotQA | 27.5% | 15.0% | 190 / 65 | 2.2 × 10⁻¹⁵ |

As the amendment requires, both readers' closed-book figures are named here. The 3B's prior is 22.5% and 15.0%, DeepSeek's 34.4% and 34.0%. The typed Constellation lifts the 3B by 12.0 and 12.5 points, and DeepSeek by 17.7 and 11.0.

**(R3) The arm order across two readers: met on all four comparisons.**

| | open reader | | deepseek-chat | |
|---|---:|---:|---:|---:|
| 2Wiki, typed − passages | +3.6 (144 / 108) | p = 0.027 | +7.3 (185 / 112) | p = 2.7 × 10⁻⁵ |
| 2Wiki, typed − vector_only | +6.4 (153 / 89) | p = 4.7 × 10⁻⁵ | +6.3 (143 / 80) | p = 2.9 × 10⁻⁵ |
| HotpotQA, typed − passages | −9.1 (88 / 179) | p = 2.7 × 10⁻⁸ | −9.9 (81 / 180) | p = 8.3 × 10⁻¹⁰ |
| HotpotQA, typed − vector_only | +4.3 (125 / 82) | p = 0.0034 | +2.2 (104 / 82) | p = 0.12 |

In each comparison both readers' differences have the same sign, and at least one has p < 0.05, which is the registered rule. On HotpotQA, typed − vector_only, only the 3B's difference is told apart from chance.

**(R4) Finding, not reading: met on both datasets.** This covers the questions that do not name their answer (2Wiki compositional and inference, HotpotQA bridge) on which both the typed Constellation's material and the passages hold the gold.

| | questions | typed / passages better | p | deepseek-chat, same questions |
|---|---:|---:|---:|---:|
| 2Wiki | 120 | 17 / 16 | 1.0 | 18 / 18, p = 1.0 |
| HotpotQA | 341 | 51 / 70 | 0.10 | 25 / 28, p = 0.78 |

Both have at least the 20 discordant questions R4 requires, and neither is told apart.

## Consequences, as written first

- **(R1) met on both.** The open reader becomes the instrument for answer sittings whose material moves on few questions: PHX-1146, PHX-1148's check and PHX-1149. Such a sitting reads its pair with it. Added here, not in the registration: both runs of the pair run under one GPU and library set, since exactness is shown only there; `scripts/mesh_qa_pair_runs.py` refuses two runs whose readers differ in model, revision, precision, GPU or libraries.
- **(R2) met on both.** Where the record says the typed Constellation beats the model's unaided prior, it says so of two readers, with both readers' closed-book figures beside it: here (above), and in this change in `AGENTS.md`, `README.md` and `llms.txt`.
- **(R3) met on all four, by the registered sign rule.** The registration reads "met" as "the record's statement about it holds for both readers on one set of prompts". Three of the four comparisons are a direction the record states and both readers show:
  - on 2Wiki, the typed Constellation is ahead of the passages;
  - on 2Wiki, it is ahead of vector-only search;
  - on HotpotQA, it is behind the passages.

  The fourth is not. On HotpotQA the record says the edges are worth nothing that can be told from chance (1.2 points, 102 / 90, p = 0.43; `question_types_hotpotqa.md`). Here DeepSeek again does not tell the arms apart (+2.2, p = 0.12), and the 3B does (+4.3, p = 0.0034). The sign is the same; the record's null holds for DeepSeek only. The registration did not foresee a comparison whose statement is a null; this etappe does not turn the 3B's difference into a statement of the record.
- **(R4) met on both.** "The lead is one of finding, not of reading" holds for two readers.
- **No default changes.**

## Read after the fact

These readings were not registered and decide nothing.

- **The two readers' differences.** On 2Wiki, the 3B's lead over the passages is about half DeepSeek's (+3.6 against +7.3). Compared question by question, the 3B's difference is the larger on 148 questions and DeepSeek's on 180 (p = 0.09), so the two readers are not told apart. The lead over vector search is the same for both (+6.4 against +6.3; 143 / 139). On HotpotQA, both readers' both-found cells lean toward the passages, the 3B's more (51 / 70, p = 0.10) than DeepSeek's (25 / 28, p = 0.78).
- **How often the two readers agree, per question.** Counts of the 1,000 questions per arm:

  | | both right | open reader only | DeepSeek only | neither |
  |---|---:|---:|---:|---:|
  | 2Wiki closed_book | 116 | 109 | 228 | 547 |
  | 2Wiki constellation_typed | 296 | 49 | 225 | 430 |
  | HotpotQA closed_book | 117 | 33 | 223 | 627 |
  | HotpotQA passages | 331 | 35 | 218 | 416 |

  Once material is shown, the 3B rarely answers what DeepSeek misses: 21 to 80 questions per material arm, against 200 to 227 the other way. With no material, on 2Wiki, it answers 109 questions DeepSeek does not.
- **On a laptop, and across environments.** The same reader file ran on an M4 Pro MacBook (MPS, float16, torch 2.11.0, transformers 5.5.4) on 150 random prompts per dataset (seed 1150).
  - **Speed.** It answered 0.33 and 0.36 prompts a second, about a tenth of the L4's rate. The four passes would take about 13 hours there.
  - **Agreement.** Its answers equal the L4's pass A on 149 and 148 of the 150. The three that differ differ in a word or an entity ("Halle" against "Johann Frederick I").
  - **What follows.** Across environments the reader is close, not exact, which is why both runs of a pair run in one.

## Limits

- **One sitting per reader, two readers.** The second is a 3B model whose prior sits 12 to 19 points below DeepSeek's.
- **The exactness is shown under one GPU and one set of library versions.** Nothing is shown across sets, and Colab's libraries change. A pair read with the open reader must therefore run both of its runs in one environment.
- **The zero of (R1) is what a reader built this way is expected to give** (one prompt at a time, argmax, deterministic algorithms), and one sitting under one GPU and library set shows it. No batched or sampled control isolates the cause. It does not show that the answers are the same in another environment (the laptop's differ on 3 of 300), nor that they are robust to a rewording of the prompt.
- **The reader was changed after DeepSeek's figures had been seen.** It was changed because Colab had assigned only T4s until then. The passes then ran on an L4, which the first registration named and on which the 7B in bfloat16 would have fit, so in the event the GPU did not force the change. The 3B is the model PHX-1109 had already used.
- **Two statements of the amendment are refuted in the event.** It said "a T4 being the only one Colab assigns this account" and that the change was forced by the GPU. On 2026-12-08, Colab assigned an L4, and all four passes ran on it. The registered rules hold: one GPU and library set for every pass, and the registered reader and precision.
- **Answers are capped at 48 tokens.** Three HotpotQA answers reached the cap.

## Reproduce

```bash
# the prompts (no model call), compared with the registered hashes
python scripts/mesh_qa_constellation.py --root data/mesh-2wiki --dataset 2wikimultihopqa \
  --arms closed_book,passages,vector_only,constellation_typed \
  --export-jobs /tmp/qa_jobs_2wikimultihopqa.jsonl.gz
# the open reader: notebooks/phx1150_open_reader.ipynb on a Colab GPU, or on a local CUDA GPU
# (--device mps or cpu elsewhere; answers across environments are close, not identical)
python notebooks/phx1150_reader.py --jobs /tmp/qa_jobs_2wikimultihopqa.jsonl.gz \
  --out /tmp/2wikimultihopqa_A.jsonl.gz --model Qwen/Qwen2.5-3B-Instruct \
  --revision aa8e72537993ba99e69dfaafa59ed015b17504d1 --dtype float16
# scoring and verdicts
python scripts/mesh_qa_constellation.py --root data/mesh-2wiki --dataset 2wikimultihopqa \
  --arms closed_book,passages,vector_only,constellation_typed \
  --answers-from /tmp/2wikimultihopqa_A.jsonl.gz \
  --out data/run_reports/qa_constellation/2wiki_1000_phx1150_open_A.json
python notebooks/phx1150_verdicts.py --json data/run_reports/phx1150/verdicts.json
```

The answer files' sha256: 2Wiki A `5da076c1…`, B `df83aeb6…`; HotpotQA A `cbb88631…`, B `1bd425d3…`; the Colab ZIP `de86ed42…`. All are under `data/run_reports/phx1150/`.
