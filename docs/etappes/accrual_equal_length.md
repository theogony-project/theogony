# Accrual at equal length (PHX-1134)

> **Abstract.** RESULTS PENDING.

**Status:** 2026-11-29. PHX-1134 in progress: the ticket and its
expectations committed (35715ea) before any length, ceiling or answer was
counted.
**Instrument:** `scripts/mesh_qa_constellation.py` at `64c2295` (snapshot:
`data/run_reports/phx1134/code-64c2295`), whose new arm
`constellation_typed_matched` holds the typed Constellation to a length given
per question; `--sizes-only --write-lengths` writes each build's lengths, and
`--length-targets` hands them to the matched arm on the other build. The two
builds are PHX-1133's: `data/mesh-hotpotqa` (no accrual, "off") and
`data/mesh-hotpotqa-named-kept` (accrual with both of PHX-1121's guards,
"kept"). The sampled 1,000 HotpotQA questions (seed 0), deepseek-chat named,
no fallback, behind the spend limit, temperature 0, SQuAD exact match against
the answer key, `gold_in_context` as each arm's ceiling, the exact two-sided
paired sign test.

## Why the entity list, not the accrued text

PHX-1133's gain came on longer material: the typed Constellation's prompt is
9,565 characters on average with accrual against 5,444 without it (+76%).
About half of the net gain lies where both builds' material already held the
answer, and a longer text could explain that half as well as a better one.

The first design held the accrual build's material to the old length by
shortening the accrued text alone. With both guards that design measures
nothing. Every link decision on the accrual build is the one the build
without it made (PHX-1133, expectation 1), so the two builds hold the same
entities and the same relations, and an accrued description is the first
reading's description with sentences appended. Cut back to the old length,
almost no accrued text would be left, and the arm would be the old build's
material in the accrual build's retrieval order. That order does differ:
accrual re-embeds a revised node's semantic vector (only the identity vector
is kept), and in a sample of 20 questions the seeds differ on 4.

So the matched arm holds the length with the entity list. It cuts or extends
the typed Constellation's entities in their ranking order, with the relations
among those kept, until the material is nearest the target; no description is
cut. Shorter material is cut from the Constellation the typed arm reads, and is
a prefix of it. Longer material is extended from one retrieved at 200
entities; there entities whose activations tie may rank in another order
(`torch.topk` breaks ties differently at another depth).

That gives four arms, a two-by-two of content and length:

| | old length | accrual length |
|---|---|---|
| off (first-reading descriptions) | **A0** typed arm, 50 entities | **B0** matched arm, more entities |
| kept (accrued descriptions) | **B1** matched arm, fewer entities | **A1** typed arm, 50 entities |

A1 against B0 asks whether accrued text beats as much text in more entities.
B1 against A0 asks whether accrued text is worth the entities it displaces at
the old budget.

## The expectations

Written into the ticket before any length, ceiling or answer was counted,
each with the figure that contradicts it:

1. **The gain is not the length.** At the accrual material's length, A1 is
   ahead of B0 at p < 0.05. Contradicted if not.
2. **Accrued text is worth the entities it displaces.** At the old length, B1
   is not behind A0. Contradicted if behind at p < 0.05; met if not
   contradicted with at least fifty discordant pairs; undecided under fifty.
3. **The accrual material holds more at equal length.** A1 holds the answer
   on more of the 1,000 questions than B0. Contradicted if not.

RESULTS PENDING.

## How to re-run

```bash
# each build's material lengths, no call
for m in mesh-hotpotqa mesh-hotpotqa-named-kept; do
  .venv/bin/python scripts/mesh_qa_constellation.py --root data/$m --dataset hotpotqa \
    --arms constellation_typed --sizes-only --passage-vectors data/mesh-hotpotqa/passage_vectors.npy \
    --write-lengths lengths_$m.json --out sizes_$m.json
done
# the sitting: on each build the typed arm and the matched arm held to the other's lengths
export THEOGONY_LLM__PROVIDER=deepseek THEOGONY_LLM__MODEL_ID=deepseek-chat
.venv/bin/python scripts/mesh_qa_constellation.py --root data/mesh-hotpotqa --dataset hotpotqa \
  --arms constellation_typed,constellation_typed_matched \
  --length-targets lengths_mesh-hotpotqa-named-kept.json --out off.json
.venv/bin/python scripts/mesh_qa_constellation.py --root data/mesh-hotpotqa-named-kept --dataset hotpotqa \
  --arms constellation_typed,constellation_typed_matched \
  --length-targets lengths_mesh-hotpotqa.json --out kept.json
```
