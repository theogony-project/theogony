# One seed or eight (PHX-1056, PHX-1139)

> **Abstract.** *Question.* Retrieval has started from one seed since
> PHX-1099, chosen on the founding mesh. PHX-1056 asked for the same A/B on
> other mesh kinds before that default could be called settled. Does one seed
> cost the material or the answers on the 2Wiki and HotpotQA meshes?
> *Method.*
> - The typed Constellation at top_k 50 with `k_seeds=1` and with
>   `k_seeds=8`, on the sampled 1,000 questions of each mesh.
> - First, with no model call, whether each material holds the gold.
> - Then one answer sitting per mesh, deepseek-chat (served by
>   deepseek-flash).
> - Expectations were committed before each step.
>
> *Result.*
> - **Material.** On 2Wiki one seed and eight hold the gold about equally
>   often (610 against 613; 79 / 82). That level total hides two opposite
>   movements: on questions that do not name their answer one seed holds it
>   more often (77 / 24), on those that do, less often (2 / 58). On HotpotQA
>   eight seeds hold the gold more often (537 against 500; 66 / 29,
>   p = 0.0002).
> - **Answers.** The HotpotQA gain in material does not reach them: one seed
>   44.0%, eight 42.8% (58 better with eight, 70 worse, p = 0.33). On 2Wiki
>   one seed is not significantly behind (48.5% against 50.7%; 75 / 97,
>   p = 0.11). Read after
>   the fact, eight seeds answer the 2Wiki questions that name their answer
>   better (66 / 32, p = 0.0008).
>
> *Limits.* One sitting per mesh; one answering model; the 2Wiki
> comparison-question reading was not an expectation. *Decision.* By the
> consequence written first, the default stays at one seed on this evidence.

**Status:** 2026-11-29. The material counted 15:34–15:57 UTC, the answers
15:59–16:09 UTC; PHX-1056 and PHX-1139 done. The expectations were committed
before each step: the material's in `ed70c58`, the answers' in `07462f2`.
**Instrument:** a snapshot of `e9e9937` (`data/run_reports/phx1056/code-e9e9937`).
It is a local merge on the unpushed branch `local/seedrun-instrument`, on no
remote branch: the harness of PR #316 with the
retrieval of PR #314. The retrieval of #314 is bit-for-bit main's, only
faster.
- **Material:** `data/run_reports/phx1056/seed_ceiling.py`. It builds the
  typed arm's prompts with `build_qa_jobs(..., k_seeds=k)` and records
  `gold_in_context` and the number of seeds per question.
- **Answers:** `scripts/mesh_qa_constellation.py --arms constellation_typed
  --seeds k`, with these settings:
  - deepseek-chat named, no fallback, behind the spend limit;
  - the sampled 1,000 questions (seed 0);
  - SQuAD exact match;
  - the exact two-sided paired sign test.
- **Meshes:** `data/mesh-2wiki` and `data/mesh-hotpotqa`, without accrual.
- **Runs:**
  `data/run_reports/qa_constellation/{hotpotqa,2wiki}_1000_phx1139_k{1,8}.json`,
  4,000 answers, every one served by deepseek-flash, none empty, 0.49 USD.
- **Check:** each run's ceilings agree with the material count on all its
  1,000 questions, 4,000 question-settings over the four runs.

## The material (PHX-1056)

Committed in `ed70c58` before the count: *narrow seeding does not cost the
material — contradicted if eight seeds hold the gold on more questions at
p < 0.05; met if not with at least fifty discordant questions; undecided under
fifty.*

| mesh | holds, one seed | holds, eight | only one / only eight | p | verdict |
|---|---:|---:|---:|---:|---|
| 2Wiki | 610 | 613 | 79 / 82 | 0.87 | met |
| HotpotQA | 500 | 537 | 29 / 66 | 0.0002 | **contradicted** |

By the dataset's pools (PHX-1127):

| mesh, pool | n | holds, one / eight | only one / only eight |
|---|---:|---|---|
| 2Wiki, not naming the answer | 521 | 296 / 243 | 77 / 24 |
| 2Wiki, naming it | 479 | 314 / 370 | 2 / 58 |
| HotpotQA, bridge | 811 | 396 / 427 | 27 / 58 |
| HotpotQA, comparison | 189 | 104 / 110 | 2 / 8 |

The seeds themselves, counted as a quantity of their own (PHX-1056). Name
anchors are added to the k seeds, so S exceeds k:

| mesh | mean S, `k_seeds=1` | mean S, `k_seeds=8` | S / top_k |
|---|---:|---:|---|
| 2Wiki | 5.24 | 11.79 | 0.105 / 0.236 |
| HotpotQA | 6.45 | 12.91 | 0.129 / 0.258 |

## The answers (PHX-1139)

Committed in `07462f2`, after the material counts and before any answer:

1. On HotpotQA, where the wider seeding holds the gold more often, it also
   answers better: eight seeds ahead at p < 0.05. Contradicted if not.
2. On 2Wiki, where the ceilings are level, narrow seeding does not answer
   worse: contradicted if eight seeds are ahead at p < 0.05; met if not with
   at least fifty discordant questions; undecided under fifty.

| mesh | EM, one seed | EM, eight | eight better / worse | p | verdict |
|---|---:|---:|---:|---:|---|
| HotpotQA | 44.0 | 42.8 | 58 / 70 | 0.33 | (1) **contradicted** |
| 2Wiki | 48.5 | 50.7 | 97 / 75 (172 pairs) | 0.11 | (2) met |

By whether the material holds the gold:

| mesh | both hold (n) | only eight (n) | only one (n) | neither (n) |
|---|---|---|---|---|
| HotpotQA | 23 / 37 (471), p = 0.09 | 28 / 2 (66) | 0 / 17 (29) | 7 / 14 (434) |
| 2Wiki | 27 / 30 (531) | 46 / 1 (82) | 1 / 39 (79) | 23 / 5 (308), p = 0.0009 |

(Cells are eight seeds better / worse.)

Where only one material holds the gold, that one answers. On HotpotQA this
nets eight seeds +9 (28 / 2 and 0 / 17), not the 37 the material count
suggests. Eight seeds lose that and more where both hold the gold (23 / 37,
p = 0.09) and where neither does (7 / 14). On 2Wiki most of the eight seeds'
net +22 lies where neither material holds the gold (23 / 5). None of these
cells was an expectation.

By the pools, read after the fact:

| mesh, pool | n | EM, one / eight | eight better / worse | p |
|---|---:|---|---:|---:|
| HotpotQA, bridge | 811 | 39.0 / 37.1 | 42 / 57 | 0.16 |
| HotpotQA, comparison | 189 | 65.6 / 67.2 | 16 / 13 | 0.71 |
| 2Wiki, not naming the answer | 521 | 29.8 / 27.4 | 31 / 43 | 0.20 |
| 2Wiki, naming it | 479 | 68.9 / 76.0 | **66 / 32** | **0.0008** |

On the 2Wiki questions that name their answer, comparisons between two
named entities, one seed costs both the material (2 / 58) and the answers
(32 / 66). PHX-1127 found the typed Constellation weakest on that dataset in the
same pool (a deficit on its 244 plain comparisons); whether eight seeds close
it against passages was not measured here. This was not an expectation; it is a lead for a ticket, not a finding to act on.

## What this changes

- By the consequence written for (1) contradicted, the material gap does not
  reach the answers, and the default stands at one seed on this evidence.
- PHX-1056's two open items are answered on two more mesh kinds:
  - the A/B, in material and in answers;
  - S reported as a quantity of its own.

  PHX-1056 is closed.
- The 2Wiki comparison-question reading stays a lead. A seed count that
  depends on the question type would be a design change. Why eight seeds reach what one does not there is not measured: name anchors
already give most of these questions several seeds at `k_seeds=1`.

## Limits

- **One sitting per mesh, one answering model.** Run to run, the one-seed arms answer as before: 44.0 on HotpotQA as in
PHX-1133's run of the same arm
(`data/run_reports/qa_constellation/hotpotqa_1000_phx1132.json`), and 48.5 on
2Wiki against 48.9 in PHX-1135's (`2wiki_1000_phx1135_off.json`). Both tickets
are on branches not yet merged. The comparisons here are within each sitting.
- **Two settings.** One seed and eight only; the sweep between them and
  above them was not run on these meshes.
- **The pools are read after the fact**, and only the expectations above were
  committed.
- **Cost by setting.** The one-seed runs cost 0.03 USD each and the eight-seed
  runs 0.21. Our reading, not checked: the one-seed prompts had been sent in
  earlier sittings, and the provider prices cached prefixes lower.

## How to re-run

`seed_ceiling.py` and `verdicts.py` live under the gitignored `data/` and are
not in the repo. The sitting ran the `e9e9937` snapshot through `PYTHONPATH`,
as `data/run_reports/phx1139/sitting.sh` does.

```bash
C=data/run_reports/phx1056/code-e9e9937
# the material, no call
for pair in "2wikimultihopqa data/mesh-2wiki" "hotpotqa data/mesh-hotpotqa"; do
  set -- $pair
  PYTHONPATH=$C/src .venv/bin/python data/run_reports/phx1056/seed_ceiling.py $1 $2 \
    data/run_reports/phx1056/seeds_$1.json
done
# the answers
for pair in "2wikimultihopqa data/mesh-2wiki 2wiki" "hotpotqa data/mesh-hotpotqa hotpotqa"; do
  set -- $pair
  for k in 1 8; do
    PYTHONPATH=$C/src THEOGONY_LLM__PROVIDER=deepseek THEOGONY_LLM__MODEL_ID=deepseek-chat \
      .venv/bin/python $C/scripts/mesh_qa_constellation.py --root $2 --dataset $1 \
      --arms constellation_typed --seeds $k \
      --out data/run_reports/qa_constellation/$3_1000_phx1139_k$k.json
  done
done
python3 data/run_reports/phx1139/verdicts.py data/run_reports/qa_constellation data/run_reports/phx1056
```
