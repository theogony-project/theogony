# Accrual at equal length on 2Wiki (PHX-1135)

> **Abstract.** *Question.* PHX-1134 separated length from content on
> HotpotQA. At the accrual material's length the accrual build still led the
> build without it given as much text in more entities, 47.8% against 45.4%
> (67 / 43, p = 0.03). Does that hold on 2WikiMultihopQA, where PHX-1121's
> guards took the typed Constellation from 47.1% to 53.3%? *Method.*
> PHX-1134's two-by-two of content and length, on PHX-1121's two 2Wiki
> builds, with the same three expectations committed before any 2Wiki count:
> - each build's material lengths counted with no call;
> - one sitting on the sampled 1,000 questions, deepseek-chat.
>
> *Result.* Two of the three expectations are contradicted:
> - (1) At the accrual material's length, the accrual build is not told apart
>   from the build without it given as much text in more entities: 53.0%
>   against 51.1% (80 better, 61 worse, p = 0.13).
> - (3) At equal length the old build's longer material even holds the answer
>   a little more often (654 against 648).
> - (2) is met. At the old length the accrual build, cut to 30.7 entities, is
>   not behind the old build's 50: 50.8% against 48.9% (84 / 65, p = 0.14).
>
> The length bought 2.2 of the sitting's 4.1 points whichever build is held
> fixed, significant on both builds (47 / 25, 50 / 28). The content's 1.9 is
> not significant on either path. The guarded build's material is 60% longer than the build
> without accrual (5,020 → 8,044 characters); PHX-1118's unguarded build is
> still not counted.
> *Limits.* One sitting; the direction is HotpotQA's, the size is not told
> apart from chance. Between sittings the arm without accrual answered 27 / 9
> better than in PHX-1121's sitting on the same ceilings, the accrual arm
> 19 / 22; whether 2Wiki's run-to-run floor is wider than HotpotQA's is not
> decided. *Decision.* By the consequence written first:
> - the sentences that quote the 2Wiki accrual gain now add that at equal
>   length it is not told apart from as much text in more entities;
> - PHX-1119 records that the equal-length evidence rests on HotpotQA alone;
> - whether that suffices for the default was for human review, and the
>   maintainer decided the same day that it does.

**Status:** 2026-11-29. Expectations committed (0fab291) before any 2Wiki
count:
- lengths counted 05:47–06:00 UTC;
- the run on the build without accrual 06:00–06:29 UTC;
- the accrual build's first run stopped at its preflight call, a DNS failure
  with no call made and nothing spent, and was started again by hand,
  06:30–06:46 UTC.

PHX-1135 done.
**Instrument:** PHX-1134's, from a snapshot of `6244e25`
(`data/run_reports/phx1135/code-6244e25`): `scripts/mesh_qa_constellation.py`
with `constellation_typed_matched`, `--sizes-only --write-lengths`,
`--length-targets` and `--matched-depth 300`. The builds are PHX-1121's:
`data/mesh-2wiki-off` (no accrual, "off") and `data/mesh-2wiki-named-kept`
(both guards, "kept"). The setup:
- the sampled 1,000 2Wiki questions (seed 0);
- deepseek-chat named (served by deepseek-flash), no fallback, behind the
  spend limit;
- SQuAD exact match, `gold_in_context` as the ceiling, and the exact
  two-sided paired sign test.

The runs:
- `data/run_reports/qa_constellation/2wiki_1000_phx1135_off.json`, 2,000
  answers, 0.30 USD;
- `2wiki_1000_phx1135_kept.json`, 2,000 answers, 0.10 USD.

All 4,000 were answered by the named model, and none is empty. The arms are
named as in PHX-1134: A0 and A1 are the typed arm on off and kept, B0 the
matched arm on off held to kept's lengths, and B1 the matched arm on kept
held to off's lengths.

## The expectations

PHX-1134's three, written into PHX-1135 before any 2Wiki length, ceiling or
answer was counted:

1. **The gain is not the length.** A1 is ahead of B0 at p < 0.05.
   Contradicted if not.
2. **Accrued text is worth the entities it displaces.** B1 is not behind A0.
   Contradicted if behind at p < 0.05; met if not contradicted with at least
   fifty discordant pairs; undecided under fifty.
3. **The accrual material holds more at equal length.** A1 holds the answer
   on more of the 1,000 questions than B0. Contradicted if not.

## The four arms

| arm | build | entities (mean) | material, characters (mean) | EM | holds the answer | EM, not naming the answer (521) | EM, naming it (479) |
|---|---|---:|---:|---:|---:|---:|---:|
| A0 | off | 50 | 5,020 | 48.9 | 61.0 | 30.1 | 69.3 |
| B0 | off | 83.4 | 8,044 | 51.1 | 65.4 | 35.3 | 68.3 |
| B1 | kept | 30.7 | 5,021 | 50.8 | 59.4 | 33.4 | 69.7 |
| A1 | kept | 50 | 8,044 | **53.0** | 64.8 | 36.5 | 71.0 |

The pools are PHX-1127's:
- not naming the answer: compositional and inference questions;
- naming it: comparison and bridge-comparison questions.

The prompts are 5,111 and 8,135 characters (+59%), the material without the
prompt's frame and question 5,020 and 8,044 (+60%). The matched arms came
near their targets:
- B0 is 0.5 characters shorter than A1 on average, 26.0 apart per question,
  2 questions more than 10% short;
- B1 is 0.6 characters longer than A0 on average, 57.7 apart per question,
  none short.

**(1) The gain is not the length — contradicted.** A1 against B0: 53.0%
against 51.1%, 80 better and 61 worse (p = 0.13).

**(2) Accrued text is worth the entities it displaces — met.** B1 against
A0: 50.8% against 48.9%, 84 / 65, 149 discordant pairs (p = 0.14). The
accrual build with 30.7 entities is not behind the old build with 50; that
it is ahead is not shown.

**(3) The accrual material holds more at equal length — contradicted.** A1
holds the answer on 648 questions, B0 on 654 (33 only in A1, 39 only in B0,
p = 0.56).

### The rest of the two-by-two

| pair | what it holds fixed | EM | better / worse | p | holds the answer |
|---|---|---:|---:|---:|---|
| A1 vs A0 | nothing (PHX-1121 again) | +4.1 | 82 / 41 | 3 × 10⁻⁴ | 648 vs 610 (49 / 11) |
| B0 vs A0 | the old build: what length buys | +2.2 | 47 / 25 | 0.01 | 654 vs 610 (44 / 0) |
| A1 vs B0 | the accrual length: what content buys | +1.9 | 80 / 61 | 0.13 | 648 vs 654 (33 / 39) |
| A1 vs B1 | the accrual build: what length buys | +2.2 | 50 / 28 | 0.02 | 648 vs 594 (54 / 0) |
| B1 vs A0 | the old length: what content buys | +1.9 | 84 / 65 | 0.14 | 594 vs 610 (40 / 56) |

Here the two paths through the table agree: the length buys 2.2 points on
either build and is significant on both. The accrued content keeps 1.9 at
either length and is significant on neither. On HotpotQA the same cells were
1.8 / 2.2 for the length and 2.4 / 2.0 for the content, with the content
significant at equal length (PHX-1134).

Read after the fact:
- Where both A1 and B0 hold the answer (615 questions), A1 answers 51 better
  and 30 worse (p = 0.03). Where only one holds it, that one answers: 17 / 0
  where only A1 does, and 1 / 19 where only B0 does, and B0 holds it alone on
  more questions (39 against 33).
- On the 521 questions that do not name their answer, the extra entities buy
  a lot on the old build (B0 vs A0 29 / 2, p = 5 × 10⁻⁷), and accrual at
  equal length adds little to that (A1 vs B0 39 / 33).

Neither reading was an expectation.

### By answer kind

| | n | A1 vs B0 (accrual length) | B1 vs A0 (old length) | A1 vs A0 | B0 vs A0 |
|---|---:|---|---|---|---|
| entity | 836 | 65 / 51 (p = 0.23) | 68 / 55 (p = 0.28) | 64 / 31 (p = 9 × 10⁻⁴) | 41 / 22 (p = 0.02) |
| date | 54 | 7 / 1 | 7 / 1 | 7 / 1 | 0 / 0 |
| yes/no | 110 | 8 / 9 | 9 / 9 | 11 / 9 | 6 / 3 |

2Wiki has 54 dates against HotpotQA's 125. Where the content carried
HotpotQA's lead, it is under ten pairs here: 7 / 1 in each comparison with
accrual, and no difference from more entities alone. None of these cells was
an expectation.

### Run to run

The typed arms were answered again, and against PHX-1121's sitting of
2026-11-28 they move as follows:
- **A1** answers 19 better and 22 worse (p = 0.76); 899 answers are
  identical.
- **A0** answers 27 better and 9 worse (p = 0.004); 897 answers are
  identical.

Both hold the answer on exactly the same questions as in that sitting.
PHX-1121's +6.2 therefore comes back as +4.1, and the difference lies in the
arm without accrual, not in the accrual build. On HotpotQA the same two comparisons gave 9 / 13 (A1) and 12 / 16 (A0)
(PHX-1134).

Two readings fit that, and this sitting cannot tell them apart:
- the model behind the name answered a little differently on 2Wiki this
  morning;
- a 27 / 9 split happened by chance among the four typed-arm comparisons
  between sittings in PHX-1134 and PHX-1135.

Either way, a difference between two sittings on 2Wiki needs more than the
few dozen discordant pairs it took on HotpotQA. The verdicts above pair arms
within this sitting.

## Against HotpotQA

| | HotpotQA (PHX-1134) | 2Wiki (here) |
|---|---|---|
| material, without → with accrual | 5,329 → 9,449 (+77%) | 5,020 → 8,044 (+60%) |
| A1 vs A0, own lengths | +4.2 (66 / 24) | +4.1 (82 / 41) |
| what length buys (B0 vs A0; A1 vs B1) | +1.8 (41 / 23); +2.2 (47 / 25) | +2.2 (47 / 25); +2.2 (50 / 28) |
| (1) A1 vs B0, equal length | **+2.4 (67 / 43, p = 0.03), met** | +1.9 (80 / 61, p = 0.13), **contradicted** |
| (2) B1 vs A0, old length | +2.0 (71 / 51, p = 0.09), met | +1.9 (84 / 65, p = 0.14), met |
| (3) ceiling A1 vs B0 | 569 vs 549, met | 648 vs 654, **contradicted** |
| typed arms run to run | 12 / 16; 9 / 13 | 27 / 9; 19 / 22 |

In exact match the content's lead points the same way on
both corpora and is of about the same size; in holding the answer it points
the other way on 2Wiki (648 against 654). It clears p < 0.05 on HotpotQA and not on 2Wiki, where the
discordant pairs are more and the lead slightly smaller. Pooling the two
corpora was not an expectation, and it is not done here.

## What this changes

- By the consequence written for (1) contradicted, the sentences that quote
  the 2Wiki accrual gain now add that at equal length it is not told apart
  from as much text in more entities (53.0% against 51.1%, 80 / 61):
  - for PHX-1121's guarded 47.1% → 53.3%, as measured;
  - for PHX-1118's unguarded 48.0% → 52.9%, as measured on the guarded build.

  That covers README.md, AGENTS.md, llms.txt, `docs/AGENT_SELF_INTEREST.md`,
  the catalogue, CHANGELOG, the etappes index, the etappes of PHX-1118,
  PHX-1120, PHX-1121 and PHX-1133, the resolutions of PHX-1118, PHX-1121 and
  PHX-1133, and PHX-1119.
- PHX-1119 gets a dated line: the equal-length evidence for the default rests
  on HotpotQA alone (PHX-1134). Whether that suffices is for human review.
- Beyond the committed consequence, the sentences that quote PHX-1134 in
  README.md, AGENTS.md, llms.txt, `docs/AGENT_SELF_INTEREST.md`, CHANGELOG's
  PHX-1134 entry, the catalogue's PHX-1119 and PHX-1134 rows, the etappes
  index's PHX-1134 row and PHX-1134's etappe add that its equal-length test
  was not met on 2Wiki.
- PHX-1119 waited on that human decision before an agent could finish it.
  The maintainer took it the same day: HotpotQA's equal-length evidence
  suffices, and PHX-1119 goes ahead with both guards.

## Limits

- **One sitting, two runs.** Two runs 30 minutes apart, the second started
  by hand after a failed preflight. The arms are paired within each run; the
  cross-build pairs span the two runs.
- **The floor.** A0's 27 / 9 against its earlier sitting is the largest of
  those four. Between September and October the 2Wiki passages arm moved
  more (62 / 38 over the whole set, PHX-1127), which PHX-1110 had put down to
  the model behind the name. The cross-build cells of this sitting (A1 against A0 or B0, and B1
  against A0) pair answers from two runs, and could carry some of the same
  between-run drift. Both content cells are among them, while both length
  cells (B0 vs A0, A1 vs B1) pair arms within one run: a shift between the
  runs would fall on the content comparisons only, the ones that came out
  not significant.
- **Equal length is not equal everything**, as in PHX-1134. The matched arm
  moves the entity count, and content includes the retrieval change accrual
  makes by re-embedding the semantic vector.
- **Ties.** B0's extension comes from a retrieval 300 deep, where tied
  activations may rank differently than at 50.
- **(2) is met as "not behind".** With 149 discordant pairs; that the accrual
  build is ahead at the old length is not shown (p = 0.14).
- **Kinds.** The date cells are under ten pairs.
- **String match.** The answers are scored by SQuAD exact match, and
  `gold_in_context` is a string match too.

## How to re-run

```bash
for m in mesh-2wiki-off mesh-2wiki-named-kept; do
  .venv/bin/python scripts/mesh_qa_constellation.py --root data/$m --dataset 2wikimultihopqa \
    --arms constellation_typed --sizes-only --passage-vectors data/mesh-2wiki/passage_vectors.npy \
    --write-lengths lengths_$m.json
done
export THEOGONY_LLM__PROVIDER=deepseek THEOGONY_LLM__MODEL_ID=deepseek-chat
.venv/bin/python scripts/mesh_qa_constellation.py --root data/mesh-2wiki-off --dataset 2wikimultihopqa \
  --arms constellation_typed,constellation_typed_matched --matched-depth 300 \
  --length-targets lengths_mesh-2wiki-named-kept.json --out off.json
.venv/bin/python scripts/mesh_qa_constellation.py --root data/mesh-2wiki-named-kept --dataset 2wikimultihopqa \
  --arms constellation_typed,constellation_typed_matched --matched-depth 300 \
  --length-targets lengths_mesh-2wiki-off.json --out kept.json
```

The standard-library snippet in PHX-1134's etappe
([`accrual_equal_length.md`](accrual_equal_length.md), "How to re-run") reads
the three expectations from these two files unchanged. Here it prints
80, 61, 0.129; 84, 65, 0.140; and 648, 654.
