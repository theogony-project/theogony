# Letters outside a–z in the label fold (PHX-1148)

> **Abstract.** *Question.* The label index folds every label to a–z, 0–9 and
> whitespace, and the name anchors fold every span the same way. A letter
> outside a–z disappears on both sides. The question's "Dụ" is looked up as
> `d`, and the node "Łódź" is stored under `d` too. Under the wide default
> anchors (PHX-1147) such a key can name a single node of another name, and a
> label that names one node takes an anchor seat first. How much does that
> cost, and does a check against it help?
>
> *Method.*
> - Two read-only passes over the label index counted the problem.
> - The check keeps an anchor hit only if one of the node's labels equals the
>   span under a fold that keeps letters (NFKD, combining marks removed). It
>   only removes hits.
> - The ticket's other option, skipping every span the fold cuts, ran as a
>   third setting beside the default.
> - The material was counted with no model call, on the cached 1,000
>   questions of 2Wiki and HotpotQA.
> - Three expectations and their consequences were committed before the
>   count.
>
> *Result.*
> - **Mostly on the label side.** A hit names a node of another name on 13
>   2Wiki and 29 HotpotQA questions. On 1 and 2 of them the span was cut; on
>   the rest the label was ("St" in "1St Baronet" finds Söğüt, stored as
>   `st`).
> - **The check, 2Wiki.** It changes the anchors and the material on exactly
>   those 13 questions, and the gold on none (673 against 673).
> - **The check, HotpotQA.** It changes them on 27 of the 29 questions. It
>   loses the gold on one and gains it on none (504 against 505).
> - **The one loss.** There the dropped hit held no seat, but losing it made
>   the fragment "S" narrower than "York". So the eighth anchor seat moved
>   from one wrong anchor (York Minster) to another (Steve), and the gold
>   entity fell out of the top 50.
> - **Skipping.** On 2Wiki it loses the gold on 14 questions and gains none
>   (659 against 673), because most spans the fold cuts find the right node.
>   On HotpotQA it moves the gold on none.
>
> *Decision.*
> - Verdicts: (M1) met on both meshes. (M2) and (M3) met on 2Wiki and
>   contradicted on HotpotQA, each by the count above.
> - (M2) carries the decision. By the consequence written first, the check
>   stays an option, off, and the default is unchanged. Skipping is not built.
> - The index fold, the ticket's first option, goes to PHX-1149.
>
> *Limits.* One count per mesh, material only, no answers. The check never
> adds a hit, so a name written without its diacritics ("Aland" for Åland)
> is still not found.

**Status:** 2026-12-02. PHX-1148 measured, the check shipped as a lever,
the default unchanged. A review then corrected the check's fold and rule, and
a recount with the corrected code reproduced every figure (see *After the
review*).

**Timeline (UTC):**
- **07:40:55.** Expectations committed, in `4300b60`.
- **07:44:49.** First launch on both meshes. It stopped at 07:44:54 on an
  error in the script (`retrieve_module.__file__`), before any question was
  counted.
- **07:47:56.** Count launched again, from the working tree that became
  `a9b31d9`.
- **07:50:12.** `a9b31d9` committed. Between the launch and the commit, `ruff
  format` changed the layout of one file.
- **07:50:44.** Verdict script written, while the counts ran and before
  either had ended.
- **07:58:12 and 08:01:12.** The 2Wiki and HotpotQA counts ended.
- **08:57:18.** The review's corrections committed in `071616a`. The recount
  of all three settings ran from that code.

**Instrument:** the scripts live in the gitignored `data/run_reports/phx1148/`.
- **Counting the problem:** `phx1148_scope.py` (spans the fold cuts) and
  `phx1148_scope_symmetric.py` (every span).
- **The material:** `fold_ceiling.py`. It calls `build_qa_jobs` and
  `_name_anchor_seeds` directly and records, per question and setting:
  - whether the material holds the gold;
  - a hash of the prompt;
  - the anchor seeds.
- **Skipping.** The instrument replaces the runtime's `label_matches` so that
  a span the fold cuts gets no hit; nothing else changes.
- **The verdicts:** `verdicts.py`, output in `verdicts.out`. The recount is
  in `fold_<mesh>_v2.json`.
- **Settings shared by all three runs:**
  - `data/mesh-2wiki` and `data/mesh-hotpotqa`, the cached 1,000 questions of
    each;
  - the typed Constellation at `top_k` 50, `k_seeds=1`;
  - the default anchors: spans of up to 14 tokens, any script, raw spans.
- **Cost:** no model call, no download, 0 USD.

## What the fold does

`_normalize_label` lower-cases a label, removes `'s`, and keeps only a–z, 0–9
and whitespace. Both sides pass through it:
- the label index, built from a node's description and tags when the node is
  written, and read by the eager linker on every write;
- the name anchors, which fold each capitalised span of the question.

The narrow anchors read only A–Z words, so only the label side was cut. The
wide anchors (PHX-1142, the default since PHX-1147) read letters of any
script, so both sides are cut, and a cut span can meet a cut label of
another name.

A hit through a key that names one node is the narrowest label there is, and
the anchors seat the narrowest labels first (PHX-1081). So a wrong hit of that
kind does not wait behind the question's real names: it takes a seat before
them.

## Counting it

Two passes, with no model call, under the default anchors:

1. **Spans the fold cuts.** Such spans occur on 97 2Wiki and 35 HotpotQA
   questions, counted against a fold that keeps letters. Almost all their hits
   are right: the node carries the same name, cut the same way.
2. **Every span.** A hit is wrong when none of the node's labels (its
   description and tags, the strings the index was built from) equals the
   span under the letter-keeping fold.

| | 2Wiki | HotpotQA |
|---|---|---|
| Questions with a wrong hit | 13 | 29 |
| … through a cut span | 1 ("Dụ" → `d` → Łódź) | 2 ("Béla" → `bla` → the Balochistan Liberation Army; "Mía" → `ma` → West Springfield, Massachusetts and MA, a prototype boat) |
| … through a cut label only | 12 | 27 |
| Wrong hits through a cut label | 12 | 31 |

The labels cut on the index side are names such as:
- Söğüt, stored as `st`. It is found on seven 2Wiki questions by the "St" of
  an ordinal "1St" (five questions: "1St Baronet" twice, "1St Viscount
  Addison", "1St Earl Of Castlehaven", "1St Earl Of Worcester") or of "St."
  (two: "St. Mary'S School", "Port Of St. Francis").
- Åland and Öland (`land`, found by "TV Land").
- Sé (`s`).
- Él (`l`, found on 2Wiki by the "L" of "James L. Robinson").
- "Lot in Islam" and Lut ibn Haran, through their tag "Lūṭ" (`l`, found on
  HotpotQA by the "L" of "H. L. Mencken").
- ʻŌlulu, a tag of *Brighamia insignis*, found by "Lulu".

On the founding gold set (47 questions, 408 spans), over the founding mesh
and over the demo mesh, no hit fails the test.

The ticket described the cut from the span side ("Åland" asked as `land`).
On the record's questions the label side carries most of it.

## The check

`retrieve(name_anchor_fold_check=True)` keeps a label-index hit as an anchor
only if one of the node's labels equals the span under `fold_label_letters`.
That fold:
- decomposes the text (NFKD) and lower-cases it;
- drops the combining marks and the spacing modifier letters (the okina and
  the half rings, which the index fold removes too);
- removes what the index fold removes, but keeps letters and digits of every
  script.

So "Łódź" folds to `łodz`, "Dụ" to `du`, "Åland" to `aland`, and "Hawaiʻi"
to `hawaii`. On text in a–z the two folds agree.

What the check leaves alone:
- the index and the eager linker, so no link decision changes;
- the meshes, which need no rebuild.

## The count

| | 2Wiki | HotpotQA |
|---|---|---|
| Material holds the gold, default | 673 | 505 |
| … check | 673 | 504 |
| … skip | 659 | 505 |
| Check: questions whose anchors move | 13 | 27 |
| Check: questions whose material moves | 13 | 27 |
| Check: gold gained / lost | 0 / 0 | 0 / 1 |
| Skip: questions whose anchors move | 87 | 31 |
| Skip: questions whose material moves | 86 | 30 |
| Skip: gold gained / lost | 0 / 14 | 0 / 0 |

Every question whose anchors or material the check moves is one the count
flagged.

On two flagged HotpotQA questions the check moves nothing. There the dropped
hit, Sé for the "S" of "Harry S. Truman" and of "M\*A\*S\*H", held no seat,
and its removal changed no other.

### The one question the check loses

> *In which year was the American politician, that both represented New York
> in the United States Senate and served as an adviser to President Richard
> Nixon, re-elected for a fourth term as U.S. Senator?* (gold: 1994)

The default material holds the gold through the entity "United States Senate
election in New York, 1994".

The check drops one hit: the span "S", a fragment of "U.S.", finds three
nodes under `s` (Steve, serine and Sé), and Sé does not carry that name. The
spans then compete for seats as follows:
- With two hits left, "S" is narrower than "York", which has three.
- So the eighth and last anchor seat goes to Steve, where by default it went
  to York Minster.
- Neither node is what the question is about. The seat moved from one wrong
  anchor to another, and the second is one of PHX-1146's fragment anchors.

What happens to the gold, in the reviewers' counterfactuals:
- In a 200-deep Constellation the 1994 election ranks 49th by default and
  64th with the check.
- At the default 50, these anchor sets keep it in the material:
  - with only the question's three right anchors (President Nixon, United
    States Senate, U.S. Senator) it ranks 14th;
  - with seven anchors, neither York Minster nor Steve, it ranks 48th;
  - with the default's eight, York Minster included, it ranks 49th.
- Adding Steve alone pushes it out of the 50.

So the default held the gold despite its wrong anchors, not through one. The
check lost it because the seat it freed went to a fragment anchor.

### Skipping costs the right anchors

Skipping the spans the fold cuts removes the hits that were right as well.
On 2Wiki it loses the gold on 14 questions. Among them are questions that
name:
- "Holm Jølsen";
- "Leonas Milčius";
- "Adam Włodek";
- "Arrête Ton Cinéma";
- "La Marca De Satanás";
- "Marcelino Manuel Da Graça".

Skipping also cannot drop the 43 wrong hits, on 39 questions, that come
through a cut label, since their spans are not cut.

## Verdicts

Written in `PHX-1148.yaml` before the count.

| | 2Wiki | HotpotQA |
|---|---|---|
| (M1) the check moves anchors and material only on flagged questions | met (13 of 13) | met (27 of 29) |
| (M2) the check loses the gold on no more questions than it gains | met (0 / 0) | **contradicted** (0 / 1) |
| (M3) skipping loses the gold on at least one question | met (14) | **contradicted** (0) |

The consequence written first: if (M2) is contradicted on either mesh, the
check stays an option, off, and the default is unchanged. Skipping is not
built into `retrieve()` in any case, so (M3) measures only what it would
cost.

The contradiction rests on one question. The rule was written to be applied
as it stands, and it is.

## After the review

Three independent reviewers checked the figures against the raw data, the
code and the registration, and a skeptic tried to refute each finding. Two
findings touched the code. Both were corrected in `071616a`, after the count.

**The fold kept the okina.** `fold_label_letters` treated the spacing
modifier letters (ʻ ʾ ʿ, Unicode Lm) as letters, while the index fold removes
them. "Hawaii" and "Hawaiʻi" share a key and folded apart, so the check would
have dropped the right node for either spelling. A scan found 10 2Wiki and 14
HotpotQA nodes it would have made unreachable by their name written without
the mark, among them:
- Kekuʻiapoiwa II;
- Oʻahu;
- al-Aḥsāʾ.

None of the 2,000 questions writes such a span, and every wrong hit counted
above involves no such letter. The fold now drops U+02B0–U+02FF with the
combining marks, and lower-cases after decomposing.

**The rule had been narrowed.** The registration says a hit counts if any of
the node's labels equals the span under the letter-keeping fold. The code
that ran first compared only the labels sharing the span's index key, and it
kept a hit none of whose labels had that key.

On both meshes the two rules drop the same hits on the same questions:
- every one of the 12,340 2Wiki and 24,653 HotpotQA hits has a label with the
  span's key;
- each rule drops 13 hits on 2Wiki and 34 on HotpotQA.

The code now applies the registered rule.

**The recount.** All three settings were counted again with `071616a`. The
result is identical to the first count on every question of both meshes:
whether the material holds the gold, the prompt's hash and the anchor seeds.

The review also corrected the documents, including the "after the fact"
reading of the one loss: the first draft said the default held the gold
through a wrong anchor. Three facts in the ticket's description were wrong as
committed in `4300b60`, and the resolution corrects them rather than the
registered text:
- **Él and "H. L. Mencken".** Él is a 2Wiki node, and the Mencken question is
  a HotpotQA one.
- **"Mía".** It finds West Springfield, Massachusetts and the boat MA, not the
  state.
- **"39".** The figure counts questions; the wrong hits through a cut label
  are 43.

## What stands

- **The defect is real, and its cost here is small.** The wide default
  anchors carry wrong hits on 1.3% of the 2Wiki questions and 2.9% of the
  HotpotQA ones. Removing them moves whether the material holds the gold on
  one question of 2,000.
- **The check is available.** `retrieve(name_anchor_fold_check=True)` reaches
  it, `DEFAULT_NAME_ANCHOR_FOLD_CHECK` stays `False`, and the answer harness
  has no flag for it.
- **Skipping spans the fold cuts is the worse remedy.** On 2Wiki it costs 14
  questions' gold, and it cannot reach the label side.
- **The index fold is PHX-1149.** A label index built under the
  letter-keeping fold would:
  - drop the wrong hits at their source;
  - find a name written without its diacritics;
  - lift the 32-row truncation behind keys that many cut names share.

  It changes what every later write links to, so it needs a replayed read to
  measure.

## Limits

- **No answers.** At most 13 and 27 questions move. That is too few for a
  paired test to tell a change from re-asking noise, which moved 23 to 35
  answers between two askings in PHX-1145.
- **One count per mesh, on meshes with accrual.**
- **The check only removes hits.** A name the question writes without its
  diacritics still misses its node.
- **The truncation is unchanged.** A label read keeps 32 rows per key, so a
  right node behind 32 others with the same cut key stays unreachable.
- **Compatibility symbols.** NFKD turns a symbol such as ™ into letters that
  the index fold deletes. So "Coca-Cola" would fail the check against a label
  "Coca-Cola™". No label in either mesh is affected.
