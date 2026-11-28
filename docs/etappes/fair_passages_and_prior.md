# The passages on equal terms, and a prompt that lets the prior answer (PHX-1131, PHX-1132)

> **Abstract.** *Question.* The README's strongest answer figure is
> PHX-1114's: on 2WikiMultihopQA the typed Constellation with the source
> paragraphs of its seed-touching entities beats five retrieved passages by
> 6.8 points of exact match, and by 8.9 with a yes/no sentence the passages
> arm did not get, while reading about three times the text. Does the lead
> survive when the passages get the sentence and as much text? And where the
> typed Constellation's material misses the answer it scored below the model
> with no material at all (4 / 18 on 2Wiki, 18 / 42 on HotpotQA): is that the
> prompt's "ONLY the material"? *Method.* One sitting of eleven arms on the
> mesh PHX-1114 measured, the same 1,000 questions, deepseek-chat, expectations
> and their consequences written into the two tickets before any of the new
> arms answered. The passage budget that reads as much as the sources arm was
> counted beforehand with no call made: fifteen passages, 9,188 characters
> against 9,161. *Result.* The leads over five passages come back in the same
> sitting (+8.0 and +8.5; in October +6.8 and +8.9). The sentence is not
> neutral for passages: it lifts five passages 5.2 points (69 / 17) — 19 of the
> wins are yes/no questions, 35 are questions of the form "which film has the
> director who …", where the plain prompt answered with the director (24) or
> the other film (11). With the sentence on both sides the lead over five
> passages is 3.3 points (157 / 124, p = 0.056). At equal length it is 5.2
> without the sentence (177 / 125, p = 0.003) and 0.7 with it on both sides
> (146 / 139, p = 0.72): the lead does not survive the two together. The two
> materials hold the answer on different questions — the sources arm on 68.0%,
> fifteen passages on 64.5% — and where only one holds it, that one wins. On
> the 521 questions that do not name their answer, the permission to answer
> from the model's own knowledge where the material is silent wins 15 / 1
> where the typed Constellation's material misses and 9 / 0 where the sources
> arm's does; against the prior those cells then read 13 / 12 and 11 / 9, too
> few pairs for the ticket's rule to decide, as are the cells where the
> material holds the answer (18 / 5, 10 / 8). Over all 1,000 questions it
> lifts every arm it was tried on: the typed Constellation 4.7 points, the
> sources arm with the sentence 3.7 (to 57.1%), five passages 5.8. On
> HotpotQA's 811 bridge questions, in a second sitting, the same reading
> comes back: 21 / 6 and 24 / 0 where the material misses, against the prior
> then 25 / 24 and 19 / 15, where it holds 16 / 7 and 19 / 5 — met, undecided,
> undecided, for both arms — and over all 1,000 questions +2.9, +3.7 and +2.3;
> five passages with the permission (57.4%) stay ahead of every Constellation
> arm. *Limits.* One sitting per corpus for PHX-1132 (PHX-1131 on 2Wiki only),
> one model; eight of PHX-1132's twelve
> cells stay undecided under its fifty-pair rule, and the four that are met
> rest on 9 to 27 discordant pairs. *Decision.* PHX-1131 closes with all three
> expectations contradicted, and the README's figure changes as the ticket said
> it would: the Constellation with its sources does not beat plain retrieval
> once the passages get the sentence and as much text. PHX-1132 closes with
> (1) met on both corpora for both arms and (2) and (3) undecided on both: the
> ticket's condition for calling the fall the prompt's — (1) and (3) met on
> both corpora — is not met, nor is its other branch, (1) contradicted; the
> documents that quote the fall keep it.

**Status:** 2026-11-28. PHX-1131 measured; README.md, llms.txt, AGENTS.md and
a dated note in `yes_no_and_sources.md` are corrected in the same change.
PHX-1132's 2Wiki half measured the same day; its HotpotQA half that evening,
in the sitting it shares with PHX-1133.
**Instrument:** `scripts/mesh_qa_constellation.py` on `data/mesh-2wiki`
(PHX-1110's mesh, 0 ticks), deepseek-chat named, no fallback, behind the spend
limit, temperature 0, 48 output tokens, SQuAD exact match against the answer
key with aliases, `gold_in_context` as each arm's ceiling, the exact two-sided
paired sign test; the pools of PHX-1127 (`answer_unnamed`: 521 compositional
and inference questions); answer kinds by `answer_kind` (a gold with a three-
or four-digit number counts as a date, which puts two film titles among the
54 dates and one date among the entities). `--sizes-only` counted the prompts
beforehand (`data/run_reports/phx1131/sizes_2wiki.json`). Run file
`data/run_reports/qa_constellation/2wiki_1000_phx1131_1132.json`: 11,000
answers, all from deepseek-chat (served by deepseek-flash), 1.56 USD. The
HotpotQA half on `data/mesh-hotpotqa` (PHX-1128's mesh, 0 ticks), the pool
there the 811 bridge questions: run file
`data/run_reports/qa_constellation/hotpotqa_1000_phx1132.json`, 7,000 answers,
all from deepseek-chat (served by deepseek-flash), 1.25 USD. PHX-1132's three
`_prior` arms took about 0.41 USD of the 2Wiki sitting by their share of its
prompt text; with the whole HotpotQA run, about 1.7 USD, under the 2 USD the
ticket allowed. Counted the HotpotQA way — all seven arms the ticket names,
four of them shared with PHX-1131 on 2Wiki — the 2Wiki share is about
0.83 USD and the total about 2.1, over it.
**Code:** the sitting ran at `2fdedb3`; the arms already measured build the
same system and user prompts byte for byte as on `main` (checked by a
reviewing agent on 144 prompts of the test mesh, and pinned in
`test_the_prompt_variants_leave_the_measured_arms_as_they_were`).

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

The arms October's sitting on the same mesh also answered come back within a
point: passages 44.9 (45.1), constellation_sources 52.9 (51.9), with the
sentence 53.4 (54.0), the typed Constellation 48.4 (48.2); the ceilings are
identical. The leads over five passages without the sentence are 8.0
(196 / 116, p = 7 × 10⁻⁶) and, for the sources arm with the sentence, 8.5
(198 / 113, p = 2 × 10⁻⁶), against October's 6.8 and 8.9. One thing did not
come back: in October the sentence took the sources arm's yes/no answers from
55.5% to 67.3%; here the arm without it already answers 62.7% of them, and
the sentence moves it to 63.6% (10 / 9). Between the two sittings each
unchanged arm answers 42 to 46 of the 1,000 questions differently.

### PHX-1131: the passages on equal terms

**(1) The sentence was not the lead — contradicted.** constellation_sources_yn
against passages_yn: 53.4% against 50.1%, 157 better and 124 worse,
p = 0.056, short of the threshold by 0.006.

**(2) The text budget was not the lead — contradicted.** Without the sentence
on either side, constellation_sources leads fifteen passages by 5.2 points
(177 / 125, p = 0.003): that half is met. With the sentence on both, the lead
is 0.7 (146 / 139, p = 0.72). The expectation needed both.

**(3) The lead is one of finding — contradicted.** Where both
constellation_sources and passages_long hold the answer (519 questions), the
sources arm is ahead, 78 / 35 (p = 6 × 10⁻⁵), 77 / 33 of it on entity answers.
By the consequence written into the ticket, the account that the lead is one
of finding does not hold at this budget. Read after the fact, with the
sentence on both sides the same cell is 57 / 42 (p = 0.16; 55 / 39 on entity
answers): most of the gap closes when the passages get the sentence too, and
what is left cannot be told from chance. Where only one of the two materials
holds the answer, that one wins: without the sentence 82 / 5 for the sources
arm on 161 questions and 68 / 0 for the fifteen passages on 126; with it
81 / 1 and 74 / 1.

By answer kind, with the sentence on both and at equal length:

| | n | sources_yn | passages_long_yn | better / worse |
|---|---:|---:|---:|---|
| entity | 836 | 52.9 | 49.5 | 134 / 106 (p = 0.08) |
| yes/no | 110 | 63.6 | 77.3 | 7 / 22 (p = 0.008) |
| date | 54 | 40.7 | 51.9 | 5 / 11 (p = 0.21) |

**What the sentence does to passages.** On the passages arm it is not the
narrow repair it was on the Constellation (PHX-1113: nothing changed on the 890
questions that are not yes/no). On five passages it wins 69 / 17 over all
questions: 19 of the wins are yes/no questions, 50 entity answers, and 35 of
those 50 are bridge_comparison questions of the form "which film has the
director who …" ("Which film has the director who was born first, Going All
The Way or Married To The Mob?"), where the plain prompt answered with the
director (24) or the other film (11). On fifteen passages it wins 75 / 25. On
the sources arm it moved nothing in this sitting (42 / 37, p = 0.65). Our
reading, not tested: a sentence that names the question's form makes the
model answer the question's form.

### PHX-1132 on 2Wiki: where the material is silent

Read on the 521 questions that do not name their answer, by whether the arm's
material holds it:

| X (misses / holds) | X misses: X_prior vs X | X misses: X vs closed_book | X misses: X_prior vs closed_book | X holds: X_prior vs X |
|---|---|---|---|---|
| constellation_typed (225 / 296) | **15 / 1** (p = 5 × 10⁻⁴) | 4 / 17 (p = 0.007) | 13 / 12 (p = 1) | 18 / 5 (p = 0.011) |
| constellation_sources_yn (158 / 363) | **9 / 0** (p = 0.004) | 4 / 11 (p = 0.12) | 11 / 9 (p = 0.82) | 10 / 8 (p = 0.81) |
| passages, no expectation (338 / 183) | 25 / 2 (p = 6 × 10⁻⁶) | 15 / 19 (p = 0.61) | 30 / 11 (p = 0.004) | 9 / 8 (p = 1) |

**(1) The instruction made the fall — met for both arms** by its rule, which
sets no floor of pairs: 15 / 1 and 9 / 0, on 16 and 9 discordant pairs. In
this sitting the fall itself is clear for the typed Constellation (4 / 17, as
4 / 18 in September) and not for the sources arm (4 / 11, p = 0.12), whose
fall had not been measured before.
**(2) The fall is undone — undecided for both** under the fifty-pair rule (25
and 20 discordant pairs).
**(3) The permission costs nothing where the material holds the answer —
undecided for both** (23 and 18 pairs). The typed Constellation's count leans
ahead (18 / 5, p = 0.011), which the rule does not grant.

Over all 1,000 questions the permission lifts the typed Constellation from
48.4% to 53.1% (81 / 34, p = 1 × 10⁻⁵), the sources arm with the sentence from
53.4% to 57.1% (64 / 27, p = 1 × 10⁻⁴), and five passages from 44.9% to 50.7%
(78 / 20, p = 3 × 10⁻⁹). For the two Constellation arms the gain lies where
the material misses (47 / 5 and 41 / 1 over all 1,000; where it holds the
answer 34 / 29 and 23 / 26); only on five passages is it also clear where the
material holds the answer (40 / 17, p = 0.003). Our reading, not tested:
there an ONLY prompt also withholds what the material and the prior know
together.

### PHX-1132 on HotpotQA: the second corpus

The second sitting, on `data/mesh-hotpotqa`, answered seven arms: closed_book,
passages, passages_prior, constellation_typed, constellation_typed_prior,
constellation_sources_yn and constellation_sources_yn_prior. Read on the 811
bridge questions (HotpotQA's `answer_unnamed`), by whether the arm's material
holds the answer:

| X (misses / holds) | X misses: X_prior vs X | X misses: X vs closed_book | X misses: X_prior vs closed_book | X holds: X_prior vs X |
|---|---|---|---|---|
| constellation_typed (415 / 396) | **21 / 6** (p = 0.006) | 22 / 36 (p = 0.087) | 25 / 24 (p = 1) | 16 / 7 (p = 0.093) |
| constellation_sources_yn (321 / 490) | **24 / 0** (p = 1 × 10⁻⁷) | 11 / 31 (p = 0.003) | 19 / 15 (p = 0.61) | 19 / 5 (p = 0.007) |
| passages, no expectation (186 / 625) | 19 / 1 (p = 4 × 10⁻⁵) | 7 / 12 (p = 0.36) | 22 / 9 (p = 0.029) | 24 / 24 (p = 1) |

**(1) The instruction made the fall — met for both arms,** 21 / 6 and 24 / 0.
The fall itself is not what it was in PHX-1128's sitting for the typed Constellation:
22 / 36 (p = 0.087) where PHX-1128 counted 18 / 42 (p = 0.003), the same
direction, not the same clearness. For the sources arm with the sentence,
whose fall on HotpotQA had not been measured, it is 11 / 31 (p = 0.003).
**(2) The fall is undone — undecided for both,** on 49 and 34 discordant
pairs: the typed cell one pair short of the rule's fifty, and level at
25 / 24.
**(3) The permission costs nothing where the material holds the answer —
undecided for both** (23 and 24 pairs). The sources arm leans ahead (19 / 5,
p = 0.007), which the rule does not grant.

| arm | EM, all 1,000 | ceiling | EM, bridge (811) | ceiling there | EM, comparison (189) |
|---|---:|---:|---:|---:|---:|
| closed_book | 34.2 | — | 27.5 | — | 63.0 |
| passages | 55.1 | 75.5 | 51.2 | 77.1 | 72.0 |
| passages_prior | **57.4** | 75.5 | 53.4 | 77.1 | 74.6 |
| constellation_typed | 44.0 | 50.0 | 39.0 | 48.8 | 65.6 |
| constellation_typed_prior | 46.9 | 50.0 | 41.9 | 48.8 | 68.3 |
| constellation_sources_yn | 46.7 | 60.7 | 41.8 | 60.4 | 67.7 |
| constellation_sources_yn_prior | 50.4 | 60.7 | 46.5 | 60.4 | 67.2 |

Over all 1,000 questions the permission lifts the typed Constellation from
44.0% to 46.9% (46 / 17, p = 3 × 10⁻⁴), the sources arm with the sentence from
46.7% to 50.4% (47 / 10, p = 8 × 10⁻⁷), and five passages from 55.1% to 57.4%
(52 / 29, p = 0.014). It does not change the order: five passages, with the
permission or without, lead every Constellation arm. The arms PHX-1128's
sitting also answered come back within 1.2 points: closed_book 34.2 (34.3),
passages 55.1 (53.9), constellation_typed 44.0 (43.9). Over all 1,000 the gain
lies mostly where the material misses (27 / 6, 26 / 1 and 24 / 1); where it
holds the answer it is 19 / 11, 21 / 9 (p = 0.043) and, for five passages,
28 / 28. The reading offered for 2Wiki's passages above — that an ONLY prompt
also withholds what the material and the prior know together — does not come
back for passages here; the one clear cell where the material holds the
answer is the sources arm's (21 / 9 over all 1,000, 19 / 5 on the bridge
questions), where on 2Wiki it was five passages'.

## What this changes

- **The README's figure,** by the consequences written into PHX-1131: the
  "8.9 with the sentence" goes, and the sentence-fair figure takes its place
  (+3.3, p = 0.056); the bold +6.8 does not survive equal terms — at equal
  length it is +5.2 (177 / 125, p = 0.003) without the sentence and +0.7
  (146 / 139, p = 0.72) with it on both sides. README.md, llms.txt and
  AGENTS.md, which quote the figure, say so; `yes_no_and_sources.md` carries a
  dated note.
- **The fall below the prior.** By PHX-1132's consequences nothing changes in
  the documents that quote it: (1) is met on both corpora for both arms, and
  (3) is undecided on both, so neither the branch that calls the fall the
  prompt's nor the one that leaves its cause open applies. What the two
  sittings do show, and the documents do not yet say: where the material
  misses, the permission wins back answers on both corpora (15 / 1, 9 / 0,
  21 / 6, 24 / 0), and no cell against the prior is then decided either way.
- **Not changed, and not decided here,** as PHX-1132 wrote: the harness's
  material prompt; changing it would make every earlier run a different
  baseline.

## What this does not show

- **One sitting, one model, one corpus** for PHX-1131. Identical arms answer
  about 4.5% of the questions differently from one sitting to the next, and
  (1) missed its threshold by 0.006.
- **Equal length is equal characters, not equal information.** Fifteen
  passages by cosine are one way to spend the budget; PHX-1089's
  Spreading-Activation passages were 5.0 points better than cosine at narrow
  hybrid seeding and level at the default.
- **The sentence's effect on passages was not foreseen**, and its mechanism is
  read from the wins, not tested.
- **PHX-1132's undecided cells.** Under fifty discordant pairs the rule grants
  nothing, in either direction — eight of twelve cells, one of them on 49
  pairs.
- **The fall moves between sittings.** On HotpotQA the typed Constellation's
  fall below the prior was 18 / 42 in PHX-1128's sitting and is 22 / 36 here, on the
  same mesh, questions and model; what the permission undoes is therefore
  measured against a fall that is itself not steady.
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
# the HotpotQA half
THEOGONY_LLM__PROVIDER=deepseek THEOGONY_LLM__MODEL_ID=deepseek-chat \
  .venv/bin/python scripts/mesh_qa_constellation.py --root data/mesh-hotpotqa --dataset hotpotqa \
  --arms closed_book,passages,passages_prior,constellation_typed,constellation_typed_prior,constellation_sources_yn,constellation_sources_yn_prior \
  --out data/run_reports/qa_constellation/hotpotqa_1000_phx1132.json
```

The cells above, from the run file, with no import from the repository (for
the HotpotQA run file the PHX-1131 lines do not apply, and `UNNAMED` is
`{"bridge"}`):

```python
import json
from math import comb

run = json.load(open("data/run_reports/qa_constellation/2wiki_1000_phx1131_1132.json"))
R = {(r["qid"], r["arm"]): r for r in run["answers"]}
Q = sorted({r["qid"] for r in run["answers"]})
UNNAMED = {"compositional", "inference"}

def cell(arm, base, keep=lambda q: True):
    b = sum(R[(q, arm)]["em"] > R[(q, base)]["em"] for q in Q if keep(q))
    w = sum(R[(q, arm)]["em"] < R[(q, base)]["em"] for q in Q if keep(q))
    p = min(1.0, 2 * sum(comb(b + w, i) for i in range(min(b, w) + 1)) / 2 ** (b + w))
    return f"{arm} vs {base}: {b} / {w}, p = {p:.2g}"

holds = lambda q, arm: R[(q, arm)]["gold_in_context"]
print(cell("constellation_sources_yn", "passages_yn"))                       # PHX-1131 (1)
print(cell("constellation_sources", "passages_long"))                        # (2)
print(cell("constellation_sources_yn", "passages_long_yn"))                  # (2)
print(cell("constellation_sources", "passages_long",
           lambda q: holds(q, "constellation_sources") and holds(q, "passages_long")))  # (3)
for x in ("constellation_typed", "constellation_sources_yn", "passages"):     # PHX-1132
    unn = lambda q: R[(q, x)]["question_type"] in UNNAMED
    print(cell(x + "_prior", x, lambda q: unn(q) and not holds(q, x)))       # (1)
    print(cell(x + "_prior", "closed_book", lambda q: unn(q) and not holds(q, x)))  # (2)
    print(cell(x + "_prior", x, lambda q: unn(q) and holds(q, x)))           # (3)
```
