# The passages on equal terms, and a prompt that lets the prior answer (PHX-1131, PHX-1132)

> **Abstract.** *Question.* The README's strongest answer figure is
> PHX-1114's: on 2WikiMultihopQA the typed Constellation with the source
> paragraphs of its seed-touching entities beats five retrieved passages by
> 6.8 points of exact match, and by 8.9 with a yes/no sentence the passages
> arm did not get, while reading about three times the text. Does the lead
> survive when the passages get the sentence and as much text? And where the
> Constellation's material misses the answer it scored below the model with no
> material at all (4 / 18 on 2Wiki, 18 / 42 on HotpotQA): is that the prompt's
> "ONLY the material"? *Method.* One sitting of eleven arms on the mesh
> PHX-1114 measured, the same 1,000 questions, deepseek-chat, expectations and
> their consequences written into the two tickets before any of the new arms
> answered. The passage budget that reads as much as the sources arm was
> counted beforehand with no call made: fifteen passages, 9,188 characters
> against 9,161. *Result.* The old figures come back in the same sitting
> (+8.0 and +8.5 against five passages without the sentence). The sentence is
> not neutral for passages: it lifts them 5.2 points (69 / 17), half of the
> wins on questions that ask which of two films or people, where the plain
> prompt often answered with a director or with the other name. With the sentence on both sides the lead over
> five passages is 3.3 points (157 / 124, p = 0.056); at equal length and with
> the sentence on both it is 0.7 (146 / 139, p = 0.72). The lead that remains
> is the material's: the sources arm holds the answer more often than fifteen
> passages (68.0% against 64.5%), and where only one of the two holds it, that
> one wins (82 / 5 and 68 / 0). The permission to answer from the model's own
> knowledge where the material is silent wins 15 / 1 on the typed
> Constellation's misses and 9 / 0 on the sources arm's, which then stand level
> with the prior (13 / 12, 11 / 9) instead of below it, and loses nothing where
> the material holds the answer (18 / 5, 10 / 8). It lifts every arm it was
> tried on: the typed Constellation 4.7 points, the sources arm with the
> sentence 3.7 (to 57.1%), five passages 5.8. *Limits.* One sitting, one
> model, one corpus so far; HotpotQA's half of PHX-1132 is outstanding; three
> of the six cells PHX-1132 reads on 2Wiki have fewer than fifty discordant
> pairs and stay undecided by the ticket's rule. *Decision.* PHX-1131 closes
> with all three expectations contradicted, and the README's figure changes as
> the ticket said it would: the Constellation with its sources does not beat
> plain retrieval on equal terms; it holds the answer a little more often. The
> harness's material prompt stays as it is until both corpora are read.

**Status:** 2026-11-28. PHX-1131 done. PHX-1132's 2Wiki half measured; its
HotpotQA sitting is queued behind the replay of PHX-1133, with which it shares
a sitting.
**Instrument:** `scripts/mesh_qa_constellation.py` on `data/mesh-2wiki`
(PHX-1110's mesh, 0 ticks), deepseek-chat named, no fallback, behind the spend
limit, temperature 0, 48 output tokens, SQuAD exact match against the answer
key with aliases, `gold_in_context` as each arm's ceiling, the exact two-sided
paired sign test; the pools of PHX-1127 (`answer_unnamed`: 521 compositional
and inference questions). `--sizes-only` counted the prompts beforehand
(`data/run_reports/phx1131/sizes_2wiki.json`). Run file
`data/run_reports/qa_constellation/2wiki_1000_phx1131_1132.json`: 11,000
answers, all from deepseek-chat (served by deepseek-flash), 1.56 USD.
**Code:** the sitting ran at `2fdedb3`; the arms already measured build the
same system and user prompts byte for byte as on `main` (checked on 144
prompts by a reviewer, and pinned in `test_the_prompt_variants_leave_the_measured_arms_as_they_were`).

## The arms

| arm | material | system prompt |
|---|---|---|
| `closed_book` | none | from your own knowledge |
| `passages` | 5 passages by cosine | ONLY the material |
| `passages_yn` | 5 passages | ONLY the material + the yes/no sentence |
| `passages_long` | 15 passages | ONLY the material |
| `passages_long_yn` | 15 passages | ONLY the material + the yes/no sentence |
| `passages_prior` | 5 passages | the material; where it does not hold the answer, your own knowledge |
| `constellation_typed` | the typed Constellation | ONLY the material |
| `constellation_typed_prior` | the typed Constellation | the material, or your own knowledge |
| `constellation_sources` | typed Constellation + 5 source paragraphs | ONLY the material |
| `constellation_sources_yn` | the same | ONLY the material + the yes/no sentence |
| `constellation_sources_yn_prior` | the same | the material, or your own knowledge + the yes/no sentence |

The yes/no sentence is PHX-1113's: "If the question is a yes/no question — it
begins with Are, Is, Do, Does, Did, Was, Were or Has — answer yes or no." The
`_prior` prompt replaces "Answer the question using ONLY the material given."
with "Answer the question using the material given; where the material does
not hold the answer, answer from your own knowledge."

## What was measured

| arm | EM, all 1,000 | ceiling | EM, answer not named (521) | ceiling there |
|---|---:|---:|---:|---:|
| closed_book | 34.6 | — | 10.2 | — |
| passages | 44.9 | 55.4 | 21.9 | 35.1 |
| passages_yn | 50.1 | 55.4 | 22.8 | 35.1 |
| passages_long | 47.7 | 64.5 | 27.1 | 51.6 |
| passages_long_yn | 52.7 | 64.5 | 27.1 | 51.6 |
| passages_prior | 50.7 | 55.4 | 26.5 | 35.1 |
| constellation_typed | 48.4 | 61.0 | 29.4 | 56.8 |
| constellation_typed_prior | 53.1 | 61.0 | 34.5 | 56.8 |
| constellation_sources | 52.9 | 68.0 | 38.4 | 69.7 |
| constellation_sources_yn | 53.4 | 68.0 | 37.8 | 69.7 |
| constellation_sources_yn_prior | **57.1** | 68.0 | 39.9 | 69.7 |

The anchors agree with October's sitting on the same mesh (PHX-1114):
passages 44.9 (45.1), constellation_sources 52.9 (51.9), with the sentence 53.4
(54.0), the typed Constellation 48.4 (48.2). Against five passages without the
sentence the sources arm leads by 8.0 (196 / 116, p = 7 × 10⁻⁶) and with it by
8.5 (198 / 113, p = 2 × 10⁻⁶), as in October.

### PHX-1131: the passages on equal terms

**(1) The sentence was not the lead — contradicted.** constellation_sources_yn
against passages_yn: 53.4% against 50.1%, 157 better and 124 worse,
p = 0.056.

**(2) The text budget was not the lead — contradicted.** Without the sentence
on either side, constellation_sources leads fifteen passages by 5.2 points
(177 / 125, p = 0.003); with it on both, by 0.7 (146 / 139, p = 0.72). The
expectation needed both.

**(3) The lead is one of finding — contradicted as written.** Where both
constellation_sources and passages_long hold the answer (519 questions), the
sources arm is ahead, 78 / 35 (p = 6 × 10⁻⁵), 77 / 33 of it on entity answers.
With the sentence on both sides the same cell reads 55 / 39 (p = 0.12): the
reading difference was the sentence's. Where only one of the two holds the
answer, that one wins: 82 / 5 for the sources arm on 161 questions, 68 / 0 for
the fifteen passages on 126.

By answer kind, with the sentence on both and at equal length:

| | n | sources_yn | passages_long_yn | better / worse |
|---|---:|---:|---:|---|
| entity | 836 | 52.9 | 49.5 | 134 / 106 (p = 0.08) |
| yes/no | 110 | 63.6 | 77.3 | 7 / 22 (p = 0.008) |
| date | 54 | 40.7 | 51.9 | 5 / 11 (p = 0.21) |

**What the sentence does to passages.** On the passages arm it is not the
narrow repair it was on the Constellation (PHX-1113: nothing changed on the 890
questions that are not yes/no). On five passages it wins 69 / 17 over all
questions, 50 / 12 of them on entity answers; 35 of the 50 are
bridge_comparison questions ("Which film has the director who was born first,
Going All The Way or Married To The Mob?"): the plain prompt answered with the
director where the question asked for the film, or with the other of the two
names, and the prompt with the sentence with the film asked for. Our reading,
not tested: a sentence that names the question's form makes the model answer
the question's form.
On fifteen passages it wins 75 / 25. On the sources arm the same sentence
moved nothing (42 / 37 over all questions, p = 0.65; yes/no 62.7% → 63.6%).

### PHX-1132 on 2Wiki: where the material is silent

Read on the 521 questions that do not name their answer, by whether the arm's
material holds it:

| X | X misses: X_prior vs X | X misses: X vs closed_book | X misses: X_prior vs closed_book | X holds: X_prior vs X |
|---|---|---|---|---|
| constellation_typed (225 / 296) | **15 / 1** (p = 5 × 10⁻⁴) | 4 / 17 (p = 0.007) | 13 / 12 (p = 1) | 18 / 5 (p = 0.011) |
| constellation_sources_yn (158 / 363) | **9 / 0** (p = 0.004) | 4 / 11 (p = 0.12) | 11 / 9 (p = 0.82) | 10 / 8 (p = 0.82) |
| passages, no expectation (338 / 183) | 25 / 2 (p = 6 × 10⁻⁶) | 15 / 19 (p = 0.61) | 30 / 11 (p = 0.004) | 9 / 8 (p = 1) |

**(1) The instruction made the fall — met for both arms.**
**(2) The fall is undone — undecided for both** under the fifty-pair rule (25
and 20 discordant pairs); neither arm is behind the prior any more.
**(3) The permission costs nothing where the material holds the answer —
undecided for both** (23 and 18 pairs); the typed Constellation is ahead there
(18 / 5), not behind.

The fall replicated in this sitting for the typed Constellation (4 / 17, as
4 / 18 in September). Over all 1,000 questions the permission lifts the typed
Constellation from 48.4% to 53.1% (81 / 34, p = 1 × 10⁻⁵), the sources arm with
the sentence from 53.4% to 57.1% (64 / 27, p = 1 × 10⁻⁴), and five passages from
44.9% to 50.7% (78 / 20, p = 3 × 10⁻⁹). The gain is not only where the material
misses: a material prompt that says ONLY also costs answers the model would
have given right from the material and its own knowledge together.

## What this changes

- **The README's figure.** By the consequences written into PHX-1131: the
  "8.9 with the sentence" goes, the sentence-fair figure is +3.3 (p = 0.056),
  and the bold +6.8 is a lead of the text budget — at equal length and with
  the sentence on both sides it is +0.7 (p = 0.72). The Constellation with its
  sources finds the answer a little more often than fifteen passages (68.0%
  against 64.5%) and reads it no better.
- **`docs/etappes/yes_no_and_sources.md`** carries a dated note.
- **Not changed:** the harness's material prompt. The `_prior` wording lifts
  every arm, and making it the default would make every earlier run a
  different baseline; whether to, waits on HotpotQA.

## What this does not show

- **One sitting, one model, one corpus** for PHX-1131. The October sitting on
  the same mesh agrees on every anchor within a point.
- **Equal length is equal characters, not equal information.** Fifteen
  passages by cosine are the budget's best plain-retrieval use only by one
  ranking; PHX-1089's Spreading-Activation passages were 5.0 points better than
  cosine at five.
- **The sentence's effect on passages was not foreseen**, and its mechanism is
  read from the 50 entity wins, not tested.
- **PHX-1132's undecided cells.** Under fifty discordant pairs the rule grants
  nothing, in either direction.
- **`gold_in_context` is a string match**, so "holds" and "misses" are
  approximations; yes/no golds rarely stand in any material.

## How to re-run

```bash
# the count before the sitting, no call made
.venv/bin/python scripts/mesh_qa_constellation.py --root data/mesh-2wiki --sizes-only \
  --arms closed_book,passages,constellation_typed,constellation_sources,constellation_sources_yn \
  --passage-vectors data/mesh-2wiki/passage_vectors.npy --out data/run_reports/phx1131/sizes_2wiki.json
# the sitting
THEOGONY_LLM__PROVIDER=deepseek THEOGONY_LLM__MODEL_ID=deepseek-chat \
  .venv/bin/python scripts/mesh_qa_constellation.py --root data/mesh-2wiki \
  --arms closed_book,passages,passages_yn,passages_long,passages_long_yn,passages_prior,constellation_typed,constellation_typed_prior,constellation_sources,constellation_sources_yn,constellation_sources_yn_prior \
  --long-passage-k 15 --passage-vectors data/mesh-2wiki/passage_vectors.npy \
  --out data/run_reports/qa_constellation/2wiki_1000_phx1131_1132.json
# the cells above, from the run file, with no import from the repository
python3 data/run_reports/phx1131/verdicts.py data/run_reports/qa_constellation/2wiki_1000_phx1131_1132.json
```
