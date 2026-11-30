# One order for tied activations (PHX-1141)

> **Abstract.** *Question.* `torch.topk` returns entities whose activations
> tie in an order that depends on how many it is asked for. A 50-deep
> Constellation was therefore not always the beginning of a 200-deep one,
> and on the record's meshes ties are the norm. Does ordering ties by CSR
> position change what the reader answers?
>
> *Method.*
> - An option, `stable_ties`, that orders the activations exactly as a full
>   stable sort would, in linear time.
> - One sitting per mesh, on 2Wiki and HotpotQA: the typed Constellation
>   at the defaults, once in `topk`'s order and once in the stable order.
> - First the material with no model call, then the answers.
> - Two expectations, with a margin of 1.5 points, committed before any
>   count.
>
> *Result.*
> - **Prompts and material.** The stable order changes 960 of the 1,000
>   2Wiki prompts and 935 of the HotpotQA ones. It changes whether the
>   material holds the gold on 3 and 1 questions.
> - **Answers.** It changes almost none: 22 / 23 on 2Wiki (47.9% against
>   48.0%) and 10 / 11 on HotpotQA (44.0% against 44.1%).
> - **Verdicts.** Both expectations are undecided. Fewer than fifty
>   questions are discordant, and re-asking identical prompts alone gives
>   20 to 33 and 15 to 17.
>
> *Decision.* By the consequence written first, the stable order stays an
> option: `retrieve(stable_ties=True)`, or `--stable-ties` in the answer
> harness. *Limits.* One sitting per mesh, one answering model, the defaults
> only.

**Status:** 2026-11-30. PHX-1141 done, the default unchanged.
- **The code.** It shipped off in `48dfb3c`. The linear form, the reversible
  flag and the expectations followed in `846e1c3`, after a review of the
  pre-registration, before the material count and before any answer.
- **The timeline.** The material was counted 02:18–02:28 UTC and the answers
  given 02:28–02:41 UTC.

**Instrument:** a snapshot of `846e1c3` (`data/run_reports/phx1141/code-846e1c3`).
The scripts live in the gitignored `data/run_reports/phx1141/`:
- **Material:** `ties_ceiling.py`, which calls `build_qa_jobs` directly and
  also times the assembly.
- **Verdicts:** `verdicts.py`, written before the sitting. After the answers,
  one line was guarded against an empty cell in the after-the-fact table. A
  cell with no questions had divided by zero; the rule code is unchanged.

**The sitting:**
- `scripts/mesh_qa_constellation.py --arms constellation_typed`, with
  `--no-stable-ties` or `--stable-ties`;
- `k_seeds=1`, narrow anchors, `top_k` 50, on the cached 1,000 questions of
  each mesh;
- deepseek-chat named, no fallback, behind a spend limit of 1 USD per run;
- SQuAD exact match and the exact two-sided paired sign test;
- 4,000 answers, every one served by deepseek-flash, none failed, 0.72 USD;
- each run's ceilings agree with the material count on all 1,000 questions.

## The change

`top_activations(activation, k, stable_ties=True)` works in three steps:
1. `torch.topk` finds the k-th value.
2. Every node at or above that value becomes a candidate.
3. Only the candidates are sorted, stably.

The output is the same as a full stable sort's, which a test checks on
random tied inputs. A tie that straddles the k-th place keeps the lower CSR
positions. On these meshes CSR position is creation order: node ids are
ULIDs and the CSR sorts them, and none of the 42,025 2Wiki or 72,703 HotpotQA
nodes share a millisecond. So among tied nodes the older one ranks first.

With the option, a shallower Constellation's entity ranking is a prefix of a
deeper one's. Its edges are not, because `max_edges` does not grow with
`top_k`. So PHX-1134's matched arm, which extends its material from a
200-deep retrieval, is still not an exact prefix.

The harness takes `--stable-ties` and `--no-stable-ties`, records the order a
run used, and passes its retrieval options to `--sizes-only` as well. Before
this change `--sizes-only` read `--seeds` alone, so a no-call count of the
wide anchors measured the narrow ones (found by PHX-1140's review).

## The material

No model call; described, not tested.

| mesh | nodes | prompts unchanged | holds, topk / stable | only stable / only topk | assembly median, topk / stable |
|---|---:|---:|---:|---:|---:|
| 2Wiki | 42,025 | 40 | 610 / 613 | 3 / 0 | 47.0 / 33.2 ms |
| HotpotQA | 72,703 | 65 | 500 / 499 | 0 / 1 | 34.5 / 30.5 ms |

The assembly was timed on 100 questions per order, `topk` first, so the
lower stable times may partly be a warm cache. The claim is only that the
stable order is not slower.

## The answers

What was known when the expectations were written:
- The `topk`-order prompts are those of PHX-1139's and PHX-1142's one-seed
  runs. This sitting confirmed it: the lengths equal PHX-1139's on all 1,000
  questions of each mesh.
- Re-asking identical prompts had changed the exact match of 20 to 23
  questions on 2Wiki and 15 to 17 on HotpotQA. In this sitting the `topk` run
  differs from the earlier ones on 24 to 33 and 16 to 17.

| expectation | EM, topk / stable | stable better / worse | discordant | p | verdict |
|---|---|---:|---:|---:|---|
| (1) 2Wiki, not worse within 1.5 points | 48.0 / 47.9 | 22 / 23 | 45 | 1.0 | undecided |
| (2) HotpotQA, the same | 44.1 / 44.0 | 10 / 11 | 21 | 1.0 | undecided |

Both are undecided by the rule as written. Neither order is ahead, and the
nets are one question each, inside the margin. But the rule asks for at least
fifty discordant questions before it calls "not worse" met, and the change
does not produce them. The answer texts differ on 104 and 106 questions;
exact match moves on 45 and 21. That is little more than re-asking alone.

Read after the fact, by pool:

| mesh, pool | n | EM, topk → stable | better / worse |
|---|---:|---|---:|
| 2Wiki, naming the answer | 479 | 67.8 → 68.7 | 18 / 14 |
| 2Wiki, the others | 521 | 29.8 → 28.8 | 4 / 9 |
| HotpotQA, comparison | 189 | 65.1 → 66.1 | 5 / 3 |
| HotpotQA, bridge | 811 | 39.2 → 38.8 | 5 / 8 |

None of these is significant. None was an expectation.

## What this changes

- **The stable order stays an option.** That is the consequence written for
  "undecided": `retrieve(stable_ties=True)`,
  `assemble_constellation(stable_ties=True)`, or `--stable-ties`.
  `DEFAULT_STABLE_TIES` stays `False`, so the record's prompts keep being
  built as they were.
- **PHX-1141 is done.** Ties can break on a stable key, and the change is
  measured in answers.
- **What would decide a switch.** On this evidence the order of ties is
  answer-neutral to within re-asking noise, which is why the
  fifty-discordant rule cannot decide it. PHX-1143 met the same limit and
  answered it with a bound on losses. A switch would need such a bound, or
  a human decision that a depth-independent order is worth an instrument
  change.
- **What a switch would rebase.** These already ran in `topk` order:
  - PHX-1140, answered on 2026-11-30;
  - PHX-1144's comparisons, with PHX-1142 and PHX-1143;
  - every figure of the record.
- **The harness fix stands either way.** `--sizes-only` passes and records
  the same retrieval options as the answer path.

## Limits

- **One sitting per mesh, one answering model.**
- **The defaults only.** At `k_seeds=8` or with the wide anchors, more
  entities tie at the cut and the change may reach more questions. It was
  not measured there.
- **The stable key is creation order** on these meshes. A hash of the node
  id, also independent of depth, was not tried. Nothing here calls for it.

## How to re-run

```bash
D=data/run_reports/phx1141
bash $D/chain.sh   # the material count, then four answer runs (about 0.7 USD)
python3 $D/verdicts.py data/run_reports/qa_constellation $D
```
