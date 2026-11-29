# Accrual at equal length (PHX-1134)

> **Abstract.** *Question.* On HotpotQA, PHX-1121's guarded accrual took the
> typed Constellation from 44.0% to 48.2% exact match (PHX-1133). Its prompt
> was also 76% longer, and about half of the net gain lay where both builds'
> material already held the answer, which a longer text could explain as well
> as a better one. How much of the gain does the length buy? *Method.* A new arm
> holds the typed Constellation to a length given per question: the length of
> the same question's material on the other build. It cuts or extends the
> entity list in ranking order and never cuts a description. Cutting the
> accrued text alone would have left almost none of it, since with both
> guards the two builds share every entity and relation. That gives four arms,
> a two-by-two of content and length, answered in one sitting on the sampled
> 1,000 questions by deepseek-chat. Three expectations, each with the figure
> that contradicts it, were committed before any length, ceiling or answer was
> counted. *Result.* All three are met. At the accrual material's length the
> accrual build still leads: 47.8% against 45.4% for the build without accrual
> given as much text in more entities (67 better, 43 worse, p = 0.03). In this
> sitting the length bought 1.8 to 2.2 of the 4.2 points and accrued content
> 2.0 to 2.4, depending on which build or which length is held fixed. At the old length the accrual build, cut
> to 27.6 entities on average, is not behind the old build's 50: 45.6% against
> 43.6% (71 / 51, p = 0.09). Read after the fact, the content's lead is clearest on
> dates: half of it at equal length (18 / 6), most of it at the old length
> (17 / 3). On entity answers the two
> equal-length comparisons do not tell the builds apart (44 / 35 and
> 48 / 46). *Limits.* One corpus, one reading model, one answering model, one
> sitting. Holding the length moves the entity count, so neither cell is equal
> in everything but content. Accrual also changes retrieval, because it
> re-embeds the semantic vector, and that change is part of "content" here.
> The ceiling expectation is met by its own rule but not significant
> (60 / 40, p = 0.06). *Decision.* By the consequence written first, the
> sentences that quote PHX-1133's gain now add that it holds at equal length,
> smaller.

**Status:** 2026-11-29. Expectations committed (35715ea) before any count;
lengths counted 03:05–03:29 UTC; the sitting 03:29–04:34 UTC, on battery.
PHX-1134 done.
**Since:** 2026-11-29, PHX-1135 ran the same two-by-two on 2Wiki: (1) and (3)
contradicted, (2) met. In exact match the content's lead points the same way there and is
not told apart from chance ([`accrual_equal_length_2wiki.md`](accrual_equal_length_2wiki.md)).
**Instrument:** `scripts/mesh_qa_constellation.py` at `64c2295` (snapshot:
`data/run_reports/phx1134/code-64c2295`). Its new arm
`constellation_typed_matched` holds the typed Constellation to a length given
per question. `--sizes-only --write-lengths` writes each build's lengths with
no call made, and `--length-targets` hands them to the matched arm on the
other build. The two builds are PHX-1133's: `data/mesh-hotpotqa` (no accrual,
"off") and `data/mesh-hotpotqa-named-kept` (accrual with both of PHX-1121's
guards, "kept"). The setup:
- the sampled 1,000 HotpotQA questions (seed 0);
- deepseek-chat named (served by deepseek-flash), no fallback, behind the
  spend limit, temperature 0;
- SQuAD exact match against the answer key, with `gold_in_context` as each
  arm's ceiling;
- the exact two-sided paired sign test.

Two runs, one per build, ran at the same time:
- `data/run_reports/qa_constellation/hotpotqa_1000_phx1134_off.json`,
  2,000 answers, 0.32 USD;
- `hotpotqa_1000_phx1134_kept.json`, 2,000 answers, 0.09 USD.

All 4,000 were answered by the named model, and none is empty. The plan had
the matched arm's lengths and ceilings counted before the sitting as well.
That count was dropped to spare the battery, since the machine had no mains
power. The expectations predate every count, and the sitting records each
answer's material length (`material_chars`) and entity count
(`entities_shown`).

## Why the entity list, not the accrued text

PHX-1133's gain came on longer material: the typed Constellation's prompt is
9,565 characters on average with accrual against 5,444 without it (+76%).
About half of the net gain lies where both builds' material already held the
answer. A longer text could explain that half as well as a better one.

The first design held the accrual build's material to the old length by
shortening the accrued text alone. With both guards that design measures
nothing:
- Every link decision on the accrual build is the one the build without it
  made (PHX-1133, expectation 1). So the two builds hold the same entities
  and the same relations.
- An accrued description is the first reading's description with sentences
  appended. Cut back to the old length, almost no accrued text would be left.
- The arm would then be the old build's material in the accrual build's
  retrieval order. That order does differ: accrual re-embeds a revised node's
  semantic vector (only the identity vector is kept), and in a sample of 20
  questions the seeds differ on 4.

So the matched arm holds the length with the entity list. It cuts or extends
the typed Constellation's entities in their ranking order, keeping the
relations among those it keeps, until the material is nearest the target. No
description is cut.
- **Shorter material** is cut from the Constellation the typed arm reads, so
  it is a prefix of it.
- **Longer material** is extended from a Constellation retrieved at 200
  entities. There, entities whose activations tie may rank in another order,
  because `torch.topk` breaks ties differently at another depth.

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

## The four arms

| arm | build | entities (mean) | material, characters (mean) | EM | holds the answer | EM, bridge (811) | EM, comparison (189) |
|---|---|---:|---:|---:|---:|---:|---:|
| A0 | off | 50 | 5,329 | 43.6 | 50.0 | 38.7 | 64.6 |
| B0 | off | 93.0 | 9,444 | 45.4 | 54.9 | 40.6 | 66.1 |
| B1 | kept | 27.6 | 5,329 | 45.6 | 52.2 | 40.4 | 67.7 |
| A1 | kept | 50 | 9,449 | **47.8** | 56.9 | 43.4 | 66.7 |

Characters here are the material's, without the prompt's frame and question,
so 5,329 and 9,449 are PHX-1133's 5,444 and 9,565. The matched arms came near
their targets:
- B0 is 4.3 characters shorter than A1 on average, 29.9 apart per question;
- B1 is 0.3 characters longer than A0 on average, 71.0 apart per question;
- no question fell more than 10% short.

**(1) The gain is not the length — met.** A1 against B0: 47.8% against 45.4%,
67 better and 43 worse (p = 0.03).

**(2) Accrued text is worth the entities it displaces — met.** B1 against A0:
45.6% against 43.6%, 71 better and 51 worse, 122 discordant pairs
(p = 0.09). The accrual build with 27.6 entities is not behind the old build
with 50. That it is ahead is not shown.

**(3) The accrual material holds more at equal length — met.** A1 holds the
answer on 569 questions, B0 on 549 (60 only in A1, 40 only in B0). The
expectation asked only for more; the difference is not significant
(p = 0.06).

### The rest of the two-by-two

| pair | what it holds fixed | EM | better / worse | p | holds the answer |
|---|---|---:|---:|---:|---|
| A1 vs A0 | nothing (PHX-1133 again) | +4.2 | 66 / 24 | 1 × 10⁻⁵ | 569 vs 500 (72 / 3) |
| B0 vs A0 | the old build: what length buys | +1.8 | 41 / 23 | 0.03 | 549 vs 500 (49 / 0) |
| A1 vs B0 | the accrual length: what content buys | +2.4 | 67 / 43 | 0.03 | 569 vs 549 (60 / 40) |
| A1 vs B1 | the accrual build: what length buys | +2.2 | 47 / 25 | 0.01 | 569 vs 522 (47 / 0) |
| B1 vs A0 | the old length: what content buys | +2.0 | 71 / 51 | 0.09 | 522 vs 500 (68 / 46) |

The 4.2 points split two ways through the table, 0.4 apart:
- holding the old build fixed, the length buys 1.8 (B0 vs A0), and the
  accrued content keeps 2.4 at equal length (A1 vs B0);
- holding the accrual build fixed, the length buys 2.2 (A1 vs B1), and the
  content 2.0 at the old length (B1 vs A0).

Length and content each bought about half. PHX-1133's 68 / 26 comes back as
66 / 24.

The ceiling moves with the length in count, not in which questions:
- Extended to the accrual length, the old build's material holds the answer
  on 49 more questions and loses none.
- Of the 72 questions accrual added to the ceiling, the longer old material
  holds 12; 37 of its own 49 are questions neither typed arm holds.
- The net gap shrinks from 69 questions (569 against 500) to 20 (60 / 40).

Where both A1 and B0 hold the answer (509 questions), A1 answers 34 better
and 20 worse (p = 0.08). Where only one holds it, that one answers: 25 / 0
where only A1 does, and 1 / 14 where only B0 does. Where neither holds it,
the two are level (7 / 9).

### By answer kind and question type

| | n | A1 vs B0 (accrual length) | B1 vs A0 (old length) | A1 vs A0 | B0 vs A0 |
|---|---:|---|---|---|---|
| entity | 812 | 44 / 35 (p = 0.37) | 48 / 46 (p = 0.92) | 42 / 21 (p = 0.01) | 29 / 17 (p = 0.10) |
| date | 125 | **18 / 6** (p = 0.02) | **17 / 3** (p = 0.003) | 18 / 1 (p = 8 × 10⁻⁵) | 7 / 2 (p = 0.18) |
| yes/no | 63 | 5 / 2 | 6 / 2 | 6 / 2 | 5 / 4 |
| bridge | 811 | 54 / 31 (p = 0.02) | 55 / 41 (p = 0.18) | 52 / 14 | 31 / 16 (p = 0.04) |
| comparison | 189 | 13 / 12 | 16 / 10 | 14 / 10 | 10 / 7 |

Read after the fact, the content's lead is clearest on dates:
- at equal length 18 / 6, 12 of the 24 net questions (entity answers 9);
- at the old length 17 / 3, 14 of the 20 net, the accrual build on about
  half the entities;
- more entities without accrual move them little (7 / 2).

On entity answers neither equal-length comparison tells the builds apart.
There the accrual gain (42 / 21) is within reach of what more entities buy
on their own (29 / 17, not significant either). No kind was an expectation, and
the cells are not corrected for how many are reported; the date cells reach
a smaller p than the whole set, the others do not.

### Run to run

The typed arms were answered again in this sitting, and their earlier
answers are the noise floor:
- **A0** against PHX-1132's run of the same arm on the same build answers
  12 better and 16 worse (p = 0.57); 892 of 1,000 answers are identical.
- **A1** against PHX-1133's run answers 9 / 13 (p = 0.52); 905 are identical.

Both hold the answer on exactly the same questions as before (1,000 of
1,000), which is as it should be for prompts built by the same code from the
same mesh. Every whole-set cell above is larger than that floor. Within kinds and
types several are not: entity answers at the old length (48 / 46), three
comparison cells (13 / 12, 14 / 10, 10 / 7), and every cell under ten pairs.

## What this changes

- By the consequence written for (1), every sentence that quotes PHX-1133's
  gain now adds that it holds at equal length, smaller (47.8% against 45.4%,
  67 / 43). That covers README.md, AGENTS.md (the Measured paragraph and the PHX-1119
  row), llms.txt, `docs/AGENT_SELF_INTEREST.md`, the catalogue (PHX-1119 and
  PHX-1133), CHANGELOG, the etappes index, PHX-1119, PHX-1133's resolution,
  `accrual_hotpotqa.md` and `accrual_guards.md`.
- PHX-1119's evidence is not a longer material alone. On HotpotQA the accrued
  descriptions answer better than the same number of characters in more
  entities, and at the old budget they answer at least as well with about
  half the entities. Whether accrual becomes the default is still that
  ticket's decision.
- Nothing here changes the order against plain retrieval: five passages lead
  every Constellation arm on HotpotQA (54.6% in PHX-1133's sitting; not asked
  again here).

## Limits

- **One corpus, one sitting.** HotpotQA only, one reading model, one
  answering model, one sitting of 1,000 questions. 2Wiki was not measured at
  equal length.
- **Equal length is not equal everything.** The matched arm holds the length
  by moving the entity count, so B0 reads more entities and more relations
  than A1, and B1 fewer than A0. What content buys is the accrued
  descriptions against the entities and relations that the same characters
  would otherwise hold. It is not the descriptions against nothing.
- **Content includes retrieval.** Accrual re-embeds a revised node's semantic
  vector. In a sample of 20 questions the seeds differ on 4. The two
  are not separated here.
- **Ties.** B0's extension comes from a retrieval 200 deep, where tied
  activations may rank in another order than at 50. Its first entities need
  not be A0's in A0's order, and how often they differ was not counted.
- **(2) and (3) are met by their own rules, not by significance.** (2) is
  "not behind" with 122 discordant pairs; that the accrual build is ahead
  there is not shown (p = 0.09). (3) asked for more, and 569 against 549 is
  more, at p = 0.06.
- **The plan's count before the sitting was skipped** for the matched arms
  (battery), as said above. The lengths in the run rows show they met their
  targets.
- **Kinds.** Each kind's cells are reported, not tested against an
  expectation.
- **String match.** The answers are scored by SQuAD exact match, and
  `gold_in_context` is a string match too.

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

The three expectations from the two run files, with the standard library only:

```python
import json
from math import comb

def sign_p(b, w):
    n = b + w
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, w) + 1)) / 2**n) if n else 1.0

off = {(r["qid"], r["arm"]): r for r in json.load(open("off.json"))["answers"]}
kept = {(r["qid"], r["arm"]): r for r in json.load(open("kept.json"))["answers"]}
qids = sorted({q for q, _ in off})
A0 = {q: off[(q, "constellation_typed")] for q in qids}
B0 = {q: off[(q, "constellation_typed_matched")] for q in qids}
A1 = {q: kept[(q, "constellation_typed")] for q in qids}
B1 = {q: kept[(q, "constellation_typed_matched")] for q in qids}

def pair(x, y):
    b = sum(x[q]["em"] > y[q]["em"] for q in qids)
    w = sum(x[q]["em"] < y[q]["em"] for q in qids)
    return b, w, sign_p(b, w)

print("(1) A1 vs B0", pair(A1, B0))   # 67, 43, 0.028
print("(2) B1 vs A0", pair(B1, A0))   # 71, 51, 0.085
print("(3) holds", sum(A1[q]["gold_in_context"] for q in qids),
      sum(B0[q]["gold_in_context"] for q in qids))   # 569, 549
```
