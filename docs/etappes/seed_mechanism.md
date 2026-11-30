# What eight seeds reach that one does not (PHX-1140)

> **Abstract.** *Question.* PHX-1139 found, after the fact, that on the 2Wiki
> questions that name their answer eight seeds answer better than one
> (66 / 32): their material holds the gold on 58 questions one seed's misses.
> What do the extra seeds reach, and does that call for a seeding that
> depends on the question's form?
>
> *Method.* First a trace with no model call: which seed carries the gold on
> those 58 questions. Then one sitting on the cached 1,000 2Wiki questions,
> in which the typed Constellation answers four times: one seed or eight,
> each with the narrow name anchors (the defaults) or the wide ones of
> PHX-1142. Six expectations were committed before the new material was
> counted and before any answer.
>
> *Result.*
> - **The trace.** On all 58 an extra vector seed carries the gold, and on
>   56 the runner-up of the MMR order does. The questions name two entities,
>   and one seed seats only the first candidate of that order. The name
>   anchors exist to seed the named entity and fail to read its name. The
>   wide anchors' material holds the gold on 51 of the 58 at one seed.
> - **The other seven.** They are names no anchor reads: five are longer
>   than six words, and in two the label index and the anchor tokenizer fold
>   the punctuation differently.
> - **The sitting.** All six expectations are met. On the naming
>   questions one seed with the wide anchors is not behind eight seeds with
>   the narrow ones (40 / 37). Eight seeds add no gain the test can detect
>   once the anchors are wide (39 / 34, net +5). Over all 1,000 questions
>   one seed with the wide anchors is not behind eight narrow seeds either.
>   In this sitting it is ahead, 52.9% against 50.1% (90 / 62, p = 0.03),
>   which the two earlier pairings of the same prompts did not reach
>   (84 / 71, 82 / 64).
>
> *Decision.* By the consequence written first, a seeding by question form
> is set aside. What the extra seeds reach is what the anchors fail to
> read, and anchors that read the name do it for every question. That
> rests on the wide anchors, whose default is PHX-1144's to decide. The
> seven unread names are PHX-1145.
>
> *Limits.* One mesh, one sitting, one answering model. Three of the four
> settings re-ask prompts the model had answered before.

**Status:** 2026-11-30. PHX-1140 done. The expectations were committed in
`40b5251`, before the material of eight seeds with the wide anchors was
counted and before any answer. The trace ran before that commit, the
material count 01:58–02:12 UTC, and the answers 02:12–02:26 UTC.

**Instrument:** a snapshot of `be95e5a` (`data/run_reports/phx1140/code-be95e5a`),
main as it stood after the merges of 2026-11-30. All the scripts below live in
the gitignored `data/run_reports/phx1140/`:
- **The trace:**
  - `trace.py`: the seeds at `k_seeds=8`, with and without the anchors, and
    every node in the material whose text names the gold;
  - `seats.py`: `select_seeds` replayed step by step, for the MMR position,
    the weight class and the pass that seated each seed.
- **The material:** `settings_ceiling.py`. It calls `build_qa_jobs` directly,
  because the harness's `--sizes-only` dropped the anchor options (fixed in
  PHX-1141's branch).
- **The verdicts:** `verdicts.py`, written before the material count. At
  02:17 UTC, while the answers ran and before any answer file existed, one
  line was added that prints the failed calls per run. The rule code is as
  written before the count.

**The sitting:**
- `scripts/mesh_qa_constellation.py --arms constellation_typed` with
  `--seeds 1` or `--seeds 8`, each with or without
  `--name-anchor-span 6 --name-anchor-unicode`;
- deepseek-chat named, no fallback, behind a spend limit of 1 USD per run;
- SQuAD exact match and the exact two-sided paired sign test;
- 4,000 answers, every one served by deepseek-flash, none failed, 0.41 USD;
- each run's ceilings agree with the material count on all 1,000 questions.

"Naming" is 2Wiki's comparison and bridge_comparison pool: 479 questions
(PHX-1127).

## The trace

PHX-1139's 58: the naming questions whose material holds the gold at
`k_seeds=8` and not at `k_seeds=1`.

| what carries the gold | questions |
|---|---:|
| an extra vector seed's text names it | 58 |
| the MMR runner-up (position 2) is such a seed (on the other two, position 3) | 56 |
| … the runner-up is the named entity's own node / a neighbour naming it (an actor, a director) / carries nothing | 45 / 11 / 2 |
| the earliest-seated carrier took a weight-class seat / an MMR seat | 41 / 17 |
| the named entity's own node is among the eight seeds | 50 |
| a narrow name anchor seeds a carrier | 0 |
| the wide anchors' material holds the gold at one seed | 51 |

("Earliest-seated" is the order `select_seeds` returns, in which the
weight-class seats come before the rest of the MMR order.)

A comparison question names two entities, for example "Which film came out
first, X or Y?", and its vector sits near both. One seed seats only the first
candidate of the MMR order. On 56 of the 58 the runner-up carries the answer:
the named entity's own node on 45, and a neighbour whose description names it
on 11. (The trace does not record what the first seed is.) The name anchors
exist to seed the named entity by name (PHX-1068), and on these questions they
do not. On 57 of the 58 the names are longer than the three words they read or
carry letters outside A–Z. The 58th, "O.K. Connery", is lost to punctuation,
below.

The wide anchors miss seven names:
- **Five longer than six words:**
  - "Music For The Advancement Of Hip Hop"
  - "Le Foto Proibite Di Una Signora Per Bene"
  - "The Last Paradises: On The Track Of Rare Animals"
  - "Una Prostituta Al Servizio Del Pubblico E In Regola Con Le Leggi Dello
    Stato"
  - "Wherever I Lay My Hat (That'S My Home)"
- **Two whose punctuation the label index and the tokenizer fold
  differently:**
  - "O.K. Connery" is stored as `ok connery`, but the tokenizer splits it at
    the periods into `o k connery`.
  - "To Mary – with Love" is stored with a double space where the dash was,
    and the span has one.

## The material

No model call. Holds the gold, by pool:

| pool | n1 | n2 | n8 | w1 | w8 |
|---|---:|---:|---:|---:|---:|
| naming (479) | 314 | 339 | 370 | 365 | 370 |
| other (521) | 296 | 286 | 243 | 301 | 248 |
| all (1,000) | 610 | 625 | 613 | 666 | 618 |

n = narrow anchors, w = wide; the digit is `k_seeds`. n2 was counted for
description only.

**(M)**, one of the two expectations on new material, was met. On the naming pool
w8 holds the gold on all seven of the seven names, on no other naming
question that w1 misses, and misses it on 2 that w1 holds. Eight seeds on top
of the wide anchors add exactly the seven names the trace predicted. On the
other pool they cost what they cost with the narrow anchors (301 → 248).

## The answers

What was known when the expectations were written:
- The prompts of n1, n8 and w1 are byte-identical to those of PHX-1139,
  PHX-1142 and PHX-1143.
- A reviewer had already paired those runs across sittings, so (0), (1),
  (3) and (4) are re-sittings of known comparisons. (M) and (2) are the
  expectations on new material.
- Re-asking identical prompts had changed the exact match of about 20
  naming questions and 2 to 4 of the others.

Measured after the sitting:
- The ceilings agree with those runs on all 1,000 questions, and so do the
  lengths where they were recorded.
- Against those runs, the exact match differs on 19–24 of the 1,000
  questions for n1 (16–21 naming), 44 (31) for n8, and 28–35 (22–27) for
  w1. Among the non-naming questions that floor is larger than was known:
  13 for n8 and 6–8 for w1.

| expectation | EM, first / second | first better / worse | p | verdict |
|---|---|---:|---:|---|
| (0) n8 ahead of n1, naming | 75.8 / 68.7 | 65 / 31 | 0.0007 | met |
| (1) w1 not behind n8, naming | 76.4 / 75.8 | 40 / 37 | 0.82 | met |
| (2) w8 no gain over w1, naming | 77.5 / 76.4 | 39 / 34 (net +5) | 0.64 | met |
| (3) w1 not behind n8, all | 52.9 / 50.1 | 90 / 62 | 0.03 | met |
| (4) w1 ahead of n1, all | 52.9 / 48.3 | 71 / 25 | 3 × 10⁻⁶ | met |

(2) was written with its power stated. At the 73 discordant questions
observed, p < 0.05 needs a net of 19, or 4.0 points on the pool. The exact
95% interval for the net reaches about +22 (4.6 points). So the met says no
gain of the size the test can detect was seen, not that there is none. Three
of the +5 come from the seven names (3 / 0). The other 70 discordant
questions split 36 / 34.

Read after the fact:
- **Eight seeds cost the other questions.**
  - In material, with either anchors: 24 gained and 77 lost with the narrow
    ones, 22 and 75 with the wide.
  - In answers the cost is significant only with the wide anchors: w8
    against w1 24 / 52 (p = 0.002), and n8 against n1 29 / 45
    (p = 0.08).
- **The wide anchors' gain lies mostly on the naming pool.** Of the net 46
  for w1 against n1, 37 are there (61 / 24). The other questions' 10 / 1 is
  significant as well (p = 0.01).

## What this changes

- **The question-form seeding is set aside**, by the consequence written for
  (1) and (2) not contradicted. On the questions it would serve, the extra
  seeds reach what the name anchors fail to read. Anchors that read the
  name do it for every question, need no rule on its form, and avoid the
  material eight seeds cost the others (301 → 248 with the wide anchors).
  Eight seeds add no gain this sitting can see once the anchors read the
  names.
- **That rests on the wide anchors.** If PHX-1144 does not make them the
  default, the question-form seeding is reopened, on the evidence of (0).
- **PHX-1145** is filed for the seven names no anchor reads: the normaliser
  and the tokenizer agreeing, and spans longer than six.
- **No default changes here.** `k_seeds` stays at 1, and the anchors stay
  narrow.

## Corrections to PHX-1142

PHX-1142's abstract says that of the 58 names, "38 names are longer than
three words, and 12 carry letters outside A–Z". Recounted on the same 58:
- 48 have more than three words (52 by the anchors' own tokenizer);
- 11 carry letters outside A–Z, and 2 are both;
- "O.K. Connery" is neither. Its periods split it.

The comment in `retrieve.py` that called every one of the 58 "such a name" is
corrected in this change, and `name_anchor_spans.md` carries a dated note.

## Limits

- **One mesh, one sitting, one answering model.** The comparisons are within
  the sitting, all answered by deepseek-flash behind `deepseek-chat`.
- **Re-asked prompts.** Three of the four settings re-ask prompts the model
  answered before, so only (M) and (2) test new material.
- **The fifty-discordant rule** is met in (1) and (2) partly by re-asking
  noise, 16 to 31 of the naming questions on identical prompts.
- **The pools are the dataset's labels**, not something the substrate can
  detect. That is part of why a seeding by question form would need a
  detector.
- **The trace** classifies seeds whose text names the gold. A seed can
  carry the gold without being what the reader used.

## How to re-run

```bash
D=data/run_reports/phx1140
PYTHONPATH=$D/code-be95e5a/src .venv/bin/python $D/trace.py \
  data/run_reports/phx1056/seeds_2wikimultihopqa.json data/run_reports/phx1142/anchors_2wiki.json \
  $D/trace_2wiki.json
PYTHONPATH=$D/code-be95e5a/src .venv/bin/python $D/seats.py $D/trace_2wiki.json $D/seats_2wiki.json
bash $D/chain.sh   # the material count, then the four answer runs (about 0.4 USD)
python3 $D/verdicts.py data/run_reports/qa_constellation $D
```
