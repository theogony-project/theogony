# The wide name anchors on questions no measurement has seen (PHX-1144)

> **Abstract.** *Question.* PHX-1142's wide name anchors and PHX-1145's raw
> spans had been measured only on the 1,000 cached questions per dataset, the
> ones whose losses suggested them. Do they hold on questions no measurement
> has seen?
>
> *Method.*
> - 600 unseen 2Wiki questions and 300 unseen HotpotQA ones, drawn with seed
>   1144 from the datasets' own dev releases minus the 1,000.
> - Their 3,971 and 2,976 passages read with deepseek-chat and replayed into
>   a new mesh per dataset with the shipped defaults, so with accrual and
>   both guards.
> - On each mesh the typed Constellation at `k_seeds=1` answers three times:
>   n, the narrow anchors (the default); w6, spans of six in any script; r14,
>   raw spans of up to 14 tokens.
> - Eight expectations, each with the figure that decides it, committed
>   before any question was drawn.
>
> *Result.*
> - **2Wiki.** w6's material holds the gold on 411 questions against n's
>   376 (35 / 0, p = 6 × 10⁻¹¹), and w6 answers 55.5% against 50.5% exact
>   match (42 / 12, p = 5 × 10⁻⁵). Read after the fact, per 1,000 questions
>   that is about the record's effect (56 / 0 and 64 / 26).
> - **HotpotQA.** The gold moves on few questions: 4 / 0 in material, 7 / 4
>   in answers (53.3% against 52.3%).
> - **r14 against w6.** No difference seen: 0 / 1 and 11 / 11 on 2Wiki,
>   1 / 0 and 2 / 3 on HotpotQA.
> - **Verdicts.** All eight expectations are met: (1) and (3) on 2Wiki, where
>   they were registered, and the six bounds on both meshes.
>
> *Decision.* By the consequence written first, the wide anchors become
> `retrieve()`'s default in r14's form, in a change of its own.
>
> *Limits.*
> - One sitting, one answering model.
> - The meshes are built with accrual; the record's were built without it.
> - The HotpotQA mesh was built on the laptop, not on Colab, with other
>   library versions. Every comparison is within one mesh.
> - 87 of the 600 2Wiki questions share a gold title with the 1,000. Read
>   after the fact, the lead holds on the 513 that do not.

**Status:** 2026-12-01. PHX-1144 done.

**The registration.** The expectations were committed on 2026-11-30 in
`e28ba2a`. Two reviews revised the registration before any question was
drawn:
- `09b5c72` added (7) and (8), and with them the condition for r14's form
  ((5) to (8) in place of (5) and (6)). It also added the rule for an
  undecided (1) or (3), and the rule that a mesh whose runs differ in served
  model, have a failed call or miss a question gets no verdict.
- `bf0c22b` (06:09 UTC) changed no expectation, only the answer-cost
  estimate (0.3 to 0.1 USD).

The notebook pins the commit of its first run, and Colab's pin is `bf0c22b`.
So every question was drawn, read and answered under the final text.

**Instrument:** a snapshot of `bf0c22b`
(`data/run_reports/phx1144/code-bf0c22b`; all 307 files of `src/`,
`scripts/` and `notebooks/` equal the commit's). Its parts:
- `scripts/qa_fresh_questions.py` draws the questions and their passages;
- `notebooks/phx1144_fresh_questions.ipynb` runs the sitting on Google Colab;
- `notebooks/phx1144_readings.py` counts the reading and drops failed rows
  before the notebook's retry;
- `notebooks/phx1144_verdicts.py` applies the eight rules, written before
  the draw.

**The sitting:**
- deepseek-chat named, no fallback, behind a spend limit;
- SQuAD exact match and the exact two-sided paired sign test;
- the material is each run's `gold_in_context`;
- 2,700 answers, every one served by deepseek-flash, none failed;
- results in `data/run_reports/phx1144/` (gitignored): the six runs in
  `runs_all/`, the verdicts in `verdicts.json`.

## The questions

The HippoRAG_v2 files every measurement since PHX-1110 reads hold exactly
1,000 questions per dataset (PHX-1143). The draw takes the datasets' own dev
releases instead:
- 2Wiki: 12,576 questions, from the dataset author's Hugging Face mirror;
- HotpotQA: 7,405, the distractor split on Hugging Face.

Both sha256 are recorded. The draw refuses a release that lacks any of the
1,000, and then removes them by id and by question text.

| | 2Wiki | HotpotQA |
|---|---:|---:|
| questions drawn (seed 1144) | 600 | 300 |
| passages / distinct texts | 3,971 / 3,970 | 2,976 / 2,975 |
| share a gold title with the 1,000 | 87 | 8 |
| identical gold set | 4 | 2 |

The types are those of the releases:
- 2Wiki: 237 compositional, 147 comparison, 137 bridge_comparison and 79
  inference;
- HotpotQA: 240 bridge and 60 comparison.

No drawn question shares an id or a question text with the 1,000; that was
checked again after the sitting. "Unseen" holds by question, not by entity.

## What ran where

The times come from Colab's file times, set against one known timestamp, so
they are approximate.

| step | 2Wiki | HotpotQA |
|---|---|---|
| reading | Colab, 2026-11-30, off-peak; 15.4 min, 1 failure retried | Colab, 2026-12-01 about 01:25–01:45 UTC, in DeepSeek's peak; two passes, the first stopped at its spend limit; 0 failures |
| mesh | Colab CPU, 476.6 min (7.2 s per paragraph) | laptop, 103.2 min (2.1 s per paragraph), 15:16–16:59 UTC |
| answers | Colab, 2026-12-01 about 00:09–00:21 UTC | laptop, 17:00–17:09 UTC |
| mesh size | 3,971 chunks, 25,730 consolidated nodes | 2,976 chunks, 22,659 consolidated nodes |

Both meshes replayed every paragraph, none missing, with accrual and both
guards (4,503 and 3,892 descriptions revised).

The HotpotQA mesh left the plan. On Colab's CPU it built at about 10 s per
paragraph and had reached 1,600 of 2,976 after 269 minutes. It was then built
on the laptop instead:
- from the readings Colab had paid for;
- with the code snapshot on `PYTHONPATH` (the answer logs show its paths);
- with the commands the notebook runs.

The Colab build was stopped, and no Colab run on HotpotQA exists. So each
dataset has one mesh, and its three runs answered from it. See
[Deviations](#deviations) for the libraries.

## The verdicts

| | expectation | 2Wiki | HotpotQA |
|---|---|---|---|
| (1) | w6's material ahead of n's at p < 0.05 | 35 / 0, p = 6 × 10⁻¹¹: **met** | — |
| (2) | w6 costs the material on at most 1% (6, 3) | 0: **met** | 0: **met** |
| (3) | w6 answers ahead of n at p < 0.05 | 42 / 12, p = 5 × 10⁻⁵: **met** | — |
| (4) | w6 worse minus better at most 9, 6 | −30 (12 worse, 42 better): **met** | −3 (4 worse, 7 better): **met** |
| (5) | r14 costs the material against w6 on at most 6, 3 | 1: **met** | 0: **met** |
| (6) | r14 worse minus better against w6 at most 9, 6 | 0 (11 worse, 11 better): **met** | +1 (3 worse, 2 better): **met** |
| (7) | r14 costs the material against n on at most 6, 3 | 1: **met** | 0: **met** |
| (8) | r14 worse minus better against n at most 9, 6 | −30 (11 worse, 41 better): **met** | −2 (5 worse, 7 better): **met** |

| mesh | holds the gold, n / w6 / r14 | EM, n / w6 / r14 |
|---|---|---|
| 2Wiki | 376 / 411 / 410 | 50.5 / 55.5 / 55.5 |
| HotpotQA | 186 / 190 / 191 | 52.3 / 53.3 / 53.0 |

The checks:
- An independent recomputation, with its own code and its own exact-match
  scoring, agrees on all fourteen verdicts and their figures.
- On HotpotQA the material was rebuilt from the mesh with the snapshot code,
  offline. `gold_in_context` and the material's length are identical on all
  300 questions in all three settings.

Two readings of the wording could be argued:
- **(2), (5), (7) as a net cost.** No verdict changes: the net costs are
  −35, +1 and −34 on 2Wiki and −4, −1 and −5 on HotpotQA, none above its
  bound.
- **(4), (6), (8) as "worse at most 9".** That would contradict three 2Wiki
  verdicts (12, 11 and 11 worse). The registered text says "at most 9 more
  questions than it answers better", which rules this reading out.

## Read after the fact

Nothing in this section was registered. The cuts are many, uncorrected for
multiplicity, and on HotpotQA no subgroup has more than 12 discordant pairs.

**Where the 2Wiki lead comes from.**

| type | questions | material, w6 / n | answers, w6 / n | EM, n → w6 |
|---|---:|---|---|---|
| comparison | 147 | 12 / 0 | 14 / 1 | 78.2 → 87.1 |
| bridge_comparison | 137 | 17 / 0 | 18 / 8 | 65.0 → 72.3 |
| compositional | 237 | 5 / 0 | 8 / 0 | 30.0 → 33.3 |
| inference | 79 | 1 / 0 | 2 / 3 | 35.4 → 34.2 |

The pattern is the record's:
- **Questions that name their answer**, the record's pool (comparison and
  bridge_comparison, 284 questions, 65 of them yes/no): 29 / 0 in material,
  32 / 9 in answers. On its 219 entity and date golds, 26 / 8.
- **The 316 that do not** (compositional and inference): 6 / 0 and 10 / 3.
- **The question text of the 35 gains.** 10 have letters outside ASCII,
  which n's tokenizer splits. The other 25 name something of four words or
  more, longer than n's span of three. This was judged from the question
  text, not traced on the mesh.

**Not carried by the overlap.** On the 513 2Wiki questions that share no gold
title with the 1,000:
- material 26 / 0 (p = 3 × 10⁻⁸);
- answers 36 / 10 (p = 2 × 10⁻⁴), 54.8% against 49.7%.

The 87 that share one go 9 / 0 and 6 / 2. There the material gains the gold
about twice as often (10.3% against 5.1%, Fisher p = 0.08), while the net
answer gain per question is about the same (4.6 and 5.1 points).

**The answers follow the material.** Of w6's 54 changed answers on 2Wiki:
- 23 are on the 35 questions whose material gained the gold, all 23 better;
- 7 / 5 are on the 387 where the material kept its length: 12 changes, 31
  per 1,000, inside the 20 to 35 that re-asking alone changes;
- 12 / 7 are on the 178 where the material changed without the gold moving.

All twelve worse answers are on questions where the gold did not move: 5
where the material kept its length, 7 where it changed.

**Against the record, per 1,000 questions.**

| 2Wiki, w6 against n | this sitting (95% interval) | record on the 1,000 |
|---|---|---|
| material gained | 58 (41–81) | 56 (PHX-1142 and PHX-1143) |
| net answers | +50 (+26 to +74) | +38 (64 / 26), +45 (64 / 19) |
| exact match | +5.0 points (+2.6 to +7.4) | +3.8, +4.5 |

On HotpotQA, 13 per 1,000 in material (record 7) and +1.0 point (+0.3,
+0.9): too few questions to say more than "similar".

**r14 against w6: no difference this sitting can see.** Its bounds test
"not worse", not "the same"; 11 / 11 on 600 questions cannot show equality
closer than about a point and a half.
- 19 of 2Wiki's 22 discordant answers fall where the two materials have the
  same length; on HotpotQA, all 5.
- On the record's 2Wiki questions r14 gained 7 per 1,000 in material
  (PHX-1145). At that rate about 4 gains were expected on these 600, and
  there are none (P = 0.015 at the record's rate).
- That fits how the record's gains were found: they were the seven names
  PHX-1140 traced on those same 1,000 questions.

**Re-asking noise inside the sitting.** Where r14's and w6's materials have
the same length, re-asking changes 33 exact matches per 1,000 on 2Wiki and 17
on HotpotQA. Both are inside the ranges the bounds were built on (20–35 and
15–23).

## The moved questions

Read after the fact, like the section above.

**HotpotQA**, traced on the mesh with the snapshot code. Each cause was
checked by adding or removing a single anchor:

| question names | n's anchors | what w6 and r14 add | gold |
|---|---|---|---|
| "Heir to the Empire trilogy" | "Empire", "Empire trilogy" | the five-word span → Thrawn trilogy | one hop, rank 42 |
| Vicente García, Ximena Sariñana | none: the ASCII tokenizer splits both | both names | the node itself, rank 1 |
| Nguyễn Văn Trỗi | eight × "US" | the name, raising the vector seed's weight to 1.0 | one hop, rank 34 |
| "Law West of the Pecos" | "West", "Pecos", "Law" | the five-word name | one hop |

The fifth gain is r14's alone. "the Spring 1945 offensive in Italy": joined
tokens drop the year, so "Spring offensive in Italy" names nothing. The raw
span keeps it and names the gold node itself.

No HotpotQA anchor under r14 is a PHX-1146 fragment. A scan of all 300
questions finds seven anchors from spans that start or end inside a word,
all of them whole words (from "Soviet–Albanian", and a typo,
"States.acieved").

**The one question r14 loses**, on 2Wiki: "Which country the director of film
The Great Adventure (1918 Film) is from?" (gold "French"). It was traced on a
label index rebuilt from the readings, because the 2Wiki mesh is not on the
laptop:
- **What n and w6 do.** A digit cannot start a token, so they join
  "Adventure" and "Film" across "(1918" into "Adventure Film". That folds to
  `adventure film`, which names eight nodes: the genre itself and seven
  films tagged with it. The question never wrote it.
- **What r14 does.** It reads `adventure 1918 film`, which names nothing.
  By the rebuilt index it fills the cap with "film" nodes instead, and its
  material does not hold the gold.
- **What is shared.** "The Great Adventure" itself anchors the same nodes in
  all three settings.

So it is neither PHX-1146's kind nor a homonym. r14 does not form a span the
question did not write. Whether w6's material reached the gold through the
`adventure film` anchor, a genre and not the film, cannot be told without the
2Wiki mesh.

Certainty differs by level:
- **The spans:** certain.
- **Which seeds changed:** not traceable without the 2Wiki mesh, which stays
  on Drive.

The same bridging forms `mystery film` on "The House Of Mystery (1933
Film)", where no setting lost the gold.

## Deviations

None of these favours one setting over another:
- 1, 2 and the duplicate texts of 5 act on a mesh's shared input;
- 4 acts on cost, and the rest of 5 on the record;
- 3 re-asked one setting before any of its answers had been seen.

Every verdict compares n, w6 and r14 on one mesh. A mesh built otherwise could
move other questions. The HotpotQA verdicts sit well inside their bounds:
material costs 0 of 3, and worse minus better −3, +1 and −2 of 6. The two
deviations that touch the HotpotQA mesh were checked further:
- its anchors were recomputed for all 300 questions;
- wherever two settings' anchor sets agree, the material is identical;
- every move of the gold falls on a question whose anchors differ;
- no file of the mesh changed during the answers (`record_firing=False`).

**1. The HotpotQA mesh was built on the laptop.** The code is the same; the
stack is not.

| | Colab (2Wiki mesh) | laptop (HotpotQA mesh) |
|---|---|---|
| Python | 3.12 | 3.13.3 |
| embedding device | CPU | MPS |
| lancedb | 0.41.0 | 0.38.0 |
| torch | 2.15.0 | 2.11.0 |
| sentence-transformers | 6.3.0 | 5.4.1 |
| transformers | 5.24.1 | 5.5.4 |
| tokenizers | 0.23.3 | 0.22.2 |
| numpy | 2.5.5 | 2.4.4 |

The embedder is the same, BAAI/bge-small-en-v1.5, loaded offline on the
laptop. No log prints the device. The table's devices are inferred from the
runtime and from the code's device choice, which takes MPS where it exists.

The one place where a library version could act differently on the anchor
path is the order in which lancedb returns rows of a label naming more than
32 nodes. Twenty such labels exist ("City" has 274 rows). They are the same
labels in all three settings, so a different order would shift some anchor
sets in no fixed direction.

A mesh built on Colab could differ from this one; that was not checked. The
sitting needs only that n, w6 and r14 share their mesh, and they do.

**2. The HotpotQA reading ran in DeepSeek's peak.**
- **Price.** It cost 3.62 USD, 1,215 µUSD per call, 2.4 times 2Wiki's
  off-peak rate. The account's balance fell by the same amount.
- **The limit.** The first pass stopped at its 2.40 USD spend limit, sized
  for the off-peak price, after 1,841 calls (2.23 USD). The second read the
  other 1,136 (1.39 USD). No passage was read twice, and none failed.
- **The guard.** The notebook refuses to start a reading pass into a peak
  unless `ALLOW_PEAK` is set. Both passes started inside one, so the guard
  was set aside; the bundle does not record how.
- **The output.** The reading is the same served model, deepseek-flash, at
  any hour. Its output grew against the record's August readings about
  equally on both datasets (output characters ×1.37 on 2Wiki, read
  off-peak, and ×1.30 on HotpotQA, read at peak).

**3. The first 2Wiki n run hit its spend limit.**
- **Why.** At 0.15 USD it stopped after 443 calls (0.135 USD), on a cold
  prompt cache.
- **What it left.** It wrote no answers.
- **The rerun.** The run on record is a complete second run of all 600
  questions (0.064 USD), as the registration's "resumed" asks.

**4. Cost.**

| | registered | spent |
|---|---|---|
| reading | about 4.3 USD off-peak | 5.67 USD (2Wiki 2.05, HotpotQA 3.62) |
| answers | about 0.1 USD | 0.30 USD, and 0.44 with the stopped run |
| balance | 5.9 USD, not topped up | 25.81 USD at the first preflight |

Without the top-up the sitting would have stopped during the HotpotQA
reading. The preflight refuses a run whose limit exceeds the balance, and
about 1.31 USD would have been left against the second pass's 1.56.

**5. Smaller departures.**
- **The join check.** The registration says the join "reproduces all 6,119"
  2Wiki corpus texts. That holds on HippoRAG_v2's own question file. On the
  release it reproduces 98.1% of 9,999 excluded paragraphs, above the
  refusal threshold of 95%; where checked, the rest differ in whitespace.
- **Duplicate texts.** Each dataset has one passage text under two titles.
  Each was read twice and replayed with the second reading. Neither is a gold
  title.
- **The bundle.** The notebook's packing cell never ran. Colab's
  per-session library lists stayed on Drive, but the first session's list
  is here. The notebook installs that list in every session and refuses one
  whose libraries differ, so every Colab step ran on it.

## What this changes

- **The default is to change**, by the consequence written first: (1) to (4) are
  met, and so are (5) to (8). The wide anchors become `retrieve()`'s default
  in r14's form: spans of up to 14 tokens, any script, looked up as the
  question wrote them.
- **That is a change of its own**, PHX-1147. It is to name the date from
  which the record's figures are at the new anchors. The earlier figures
  stand as measured at the narrow ones. No default changes here.
- **PHX-1140's set-aside of a seeding by question form stands.** It rested on
  this default.
- **PHX-1146 stays open.** It is the fragment anchors r14 forms inside names
  spelled in single letters. None appeared on HotpotQA, where all 300
  questions were scanned. On 2Wiki, where only an index rebuilt from the
  readings was at hand:
  - r14 forms `so` and `os` inside "S.O.S.", fragments of PHX-1146's kind.
    They name no node there, and that question's material is the same in all
    three settings.
  - "A.-M. Julien" folds to `am`, a whole-initials acronym like PHX-1145's
    T.I.; the gold did not move on that question.
  - The other spans that start inside a word are ordinals such as "1St
    Baronet", which n and w6 form as well.

## Limits

- **One sitting, one answering model.** Every answer was given by
  deepseek-flash behind `deepseek-chat`.
- **Three things change at once** against the record:
  - the questions;
  - the mesh kind (accrual with both guards);
  - the reader behind `deepseek-chat`. The record's meshes were read in
    August, before PHX-1125's upgrade, and these readings are about a third
    longer.

  That the effect repeats cannot be laid on the questions alone. It can be
  said that it holds with all three changed.
- **HotpotQA decides little.** Its expectations are bounds. There the change
  moves the gold on 4 to 5 of 300 questions, though it changes the material
  on 36 and 46.
- **2Wiki's traces are from question text and a rebuilt index**, not from its
  mesh.
- **The record's questions and these share entities.** On 87 of the 600
  questions a gold title is shared; the after-the-fact reading finds the lead
  on the other 513 too.

## How to re-run

```bash
D=data/run_reports/phx1144
# the verdicts, from the six runs (standard library only)
python3 $D/code-bf0c22b/notebooks/phx1144_verdicts.py $D/runs_all --json $D/verdicts.json
# the HotpotQA mesh rebuilt from the readings (--fresh), then n, w6 and r14
# (about 0.12 USD); it overwrites build_hotpotqa_local.log,
# answer_hotpotqa_*.log and local_runs/, so copy them first, and copy
# local_runs/ into runs_all/ before the verdicts
bash $D/chain.sh
```

The whole sitting, from the draw on: `notebooks/phx1144_fresh_questions.ipynb`
on Colab, with `REF` set to a branch or tag at `bf0c22b` and a DeepSeek key as
a Colab secret. That costs about 4.3 USD off-peak; this sitting spent 6.1, with
one reading at peak.
