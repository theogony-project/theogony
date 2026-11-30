# Name anchors read as the question wrote them (PHX-1145)

> **Abstract.** *Question.* PHX-1140 found seven names that even PHX-1142's
> wide anchors do not read: five longer than six words, and two whose
> punctuation the label index and the anchor tokenizer fold differently.
> Does looking a span up as the question wrote it, with a longer span limit,
> reach them without costing other questions?
>
> *Method.*
> - An option, `name_anchor_raw_spans`. It takes the question's own text
>   from a span's first token to its last, runs of whitespace made one, so
>   the label index folds it with the same function as the label.
> - Four settings on 2Wiki and HotpotQA, each on its cached 1,000 questions:
>   the wide anchors (w6), and raw spans of at most 6, 9 and 14 tokens.
> - First the material, with no model call. Then a rule written in advance
>   picks a span limit, and one answer sitting per mesh compares that
>   setting with w6.
>
> *Result.*
> - **Material.** On 2Wiki, raw spans of up to 14 tokens hold the gold on
>   all seven names and lose none (673 against 666). On HotpotQA they lose
>   two (505 against 507).
> - **The rule** chose 14.
> - **Answers.** No worse on either mesh: 19 / 16 on 2Wiki (52.5% against
>   52.2%) and 15 / 7 on HotpotQA (44.7% against 43.9%).
> - **Verdicts.** All three expectations are met: (M1), (M2) for each raw
>   setting, and (A) on both meshes.
>
> *Decision.* By the consequence written first, raw spans of up to 14
> tokens join the wide anchors as the option PHX-1144 measures for a
> default. No default changes here.
>
> *Limits.* One sitting per mesh, one answering model. Of the two HotpotQA
> losses, one comes from a new kind of miss, PHX-1146; the other from a
> name whose fold is also another node's acronym.

**Status:** 2026-11-30. PHX-1145 done, the default unchanged.
- **The code.** It shipped off in `17797e7`. The whitespace fold and the
  revised registration followed in `002e71e`, after a review of the first
  registration (`01451bb`), before the material count and before any
  answer.
- **The timeline.** The material was counted 03:54–04:28 UTC and the
  answers given 04:28–04:40 UTC.

**Instrument:** a snapshot of `002e71e` (`data/run_reports/phx1145/code-002e71e`).
The scripts live in the gitignored `data/run_reports/phx1145/` and were all
written before the count:
- `spans_ceiling.py`: the material, through `build_qa_jobs`;
- `choose.py`: the span-limit rule;
- `verdicts.py`: recomputes the choice, asserts that the ceilings agree, and
  checks the premise;
- `chain.sh`: runs the whole sitting.

**The sitting:**
- deepseek-chat named, no fallback, behind a spend limit of 1 USD per run;
- SQuAD exact match and the exact two-sided paired sign test;
- 4,000 answers, every one served by deepseek-flash, none failed, 0.15 USD;
- each run's ceilings agree with the material count on all 1,000 questions;
- w6's material equals PHX-1140's w1 (2Wiki) and PHX-1142's wide run
  (HotpotQA) on all 1,000.

## What the option changes

The label index stores a label folded by `_normalize_label`: lowercased, a
possessive `'s` dropped, and every character outside `a–z`, `0–9` and
whitespace deleted in place. The anchors used to join their tokens with
single spaces before folding. So the two sides disagree wherever the
question has something between its tokens:

| name in the question | its label, folded | joined tokens | raw span |
|---|---|---|---|
| O.K. Connery | `ok connery` | `o k connery` | `ok connery` |
| To Mary – With Love | `to mary  with love` | `to mary with love` | `to mary  with love` |
| The 2000 ICC KnockOut Trophy (an illustration; no label matches) | `the 2000 icc knockout trophy` | `the icc knockout trophy` | `the 2000 icc knockout trophy` |

The change is broader than the seven names. Counted from the question text
before the registration was committed, it changes how at least one span
folds on 123 of the 2Wiki questions at span 6 (127 at span 14) and on 172 of
the HotpotQA ones (222).

## The material

No model call. Holds the gold:

| mesh | w6 | r6 | r9 | r14 | gained / lost against w6 (r6, r9, r14) |
|---|---:|---:|---:|---:|---|
| 2Wiki | 666 | 668 | 672 | 673 | 2 / 0, 6 / 0, 7 / 0 |
| HotpotQA | 507 | 505 | 505 | 505 | 0 / 2 for each |

- **(M1) met.** On 2Wiki:
  - r6 holds the gold on the two punctuation names;
  - r9 also on the four names of seven to nine tokens;
  - r14 on all seven.
- **(M2) met for every setting.** None loses more than three questions on
  either mesh: 0 on 2Wiki, 2 on HotpotQA.

The rule chose 14, its first clause: r14 holds all seven and meets (M2). A
reviewer's read-only lookup before the count had shown that no lower limit
could, so the choice was known to be 14 or a fallback.

## The answers

What was known before the sitting:
- w6's prompts are those of PHX-1140's w1 and PHX-1142's wide runs.
- Re-asking them changes the exact match of 27 to 35 2Wiki questions and 23
  HotpotQA ones.

| mesh | EM, w6 / r14 | r14 better / worse | w6 net lead | p | (A) |
|---|---|---:|---:|---:|---|
| 2Wiki | 52.2 / 52.5 | 19 / 16 | −3 | 0.74 | met |
| HotpotQA | 43.9 / 44.7 | 15 / 7 | −8 | 0.13 | met |

(A) is contradicted only if w6 is ahead at p < 0.05, or if w6's net lead is
twelve or more. Neither is near. The discordance, 35 and 22, is about what
re-asking alone gives, so r14 is not shown to answer better either.

Read after the fact, on the questions whose material moved: 4 / 0 on the
seven 2Wiki names, and 0 / 1 on the two HotpotQA losses.

## The two HotpotQA losses

Both questions name something spelled in single letters, "M*A*S*H" and
"T.I.". The raw spans read those names correctly: r14 anchors the nodes
"M*A*S*H" and "T.I.", which w6 never found. The two losses have different
causes.

**M*A*S*H: fragments (PHX-1146).** A span may begin or end inside such a
name, and its raw text then folds to a multi-letter fragment. Three of them
name unrelated nodes by acronym:
- `ma`, from "M*A": "West Springfield, Massachusetts";
- `mas`, from "M*A*S": "multi-agent systems";
- `as`, from "A*S": "application systems".

`sh` and `ash` name nothing. Under the cap of eight anchors those three push
out "Kentucky Jones", the series the answer hangs on, which w6 had anchored.

Joined tokens formed no such fragment: `m a s` names nothing where `mas` does.
Single-letter anchors from the same names were there before. w6 already seeds
methionine (`m`) and threonine (`t`) on this question, from the one-letter
codes of amino acids.

**T.I.: a homonym.** The whole name folds to `ti`. That is the name itself,
not a fragment, and it names three nodes: T.I. the musician, "Texas
Instruments" (tagged TI), and a paragraph concept. They are added to w6's
five anchors without displacing any. The reviewer took Texas Instruments
alone out of that lookup, and the gold came back. A word-boundary rule would
not reach this case. It is the anchors' existing ambiguity, a label naming
several nodes, now reached because raw spans read "T.I." at all.

PHX-1146 asks for raw spans that begin and end only at a word boundary of the
question. That covers the first loss, not the second, and its effect is not
measured here.

## What this changes

- **Raw spans of up to 14 tokens join the wide anchors** as the option
  PHX-1144 measures for a default, by the consequence for (M2) and (A) met
  on both meshes:
  `retrieve(name_anchor_max_span=14, name_anchor_unicode=True, name_anchor_raw_spans=True)`,
  or `--name-anchor-span 14 --name-anchor-unicode --name-anchor-raw-spans`.
- **No default changes.** The anchors stay narrow until PHX-1144.
- **PHX-1146** is filed for the fragment anchors, which cost one of the two
  HotpotQA questions.

## Limits

- **One sitting per mesh, one answering model.**
- **`k_seeds=1` only.** Raw spans were not measured with more seeds.
- **The (A) bound** allows a loss of up to eleven questions net, about one
  point. A smaller loss would pass, and none was seen.
- **The two mechanisms** are read off the anchors of two questions. How
  often fragments or homonyms displace an anchor elsewhere is not counted.

## How to re-run

```bash
D=data/run_reports/phx1145
bash $D/chain.sh   # the material count, the rule, then four answer runs (about 0.15 USD)
python3 $D/verdicts.py data/run_reports/qa_constellation $D $(python3 $D/choose.py $D)
```
