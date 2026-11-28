# Guarded accrual on a second corpus (PHX-1133)

> **Abstract.** *Question.* PHX-1118 measured description accrual — a node's
> description grows when a later passage mentions the entity — on
> 2WikiMultihopQA only, and PHX-1121 guarded it there: accrue only from a
> mention that names its node, and keep the node's identity vector as it was
> created. PHX-1119 would make the guarded accrual the reader's default on
> that evidence. PHX-1128 has since shown that a reading of 2Wiki can be a
> property of 2Wiki: the by-type lead did not carry over to HotpotQA. Does the
> guarded accrual? *Method.* The 9,811 cached readings of HotpotQA that
> PHX-1128's mesh was built from, replayed once more with both guards, no
> model call; the link decisions compared with that mesh's, mention by
> mention; one answer sitting on the sampled 1,000 questions, the typed
> Constellation, the sources arm with the yes/no sentence and five passages on
> each build, deepseek-chat. Three expectations, each with the figure that
> contradicts it, were committed while the build ran and before any answer.
> *Result.* All three are met. Every one of the 87,431 link decisions is the
> one the build without accrual made, while 6,857 nodes carry accrued text
> (13,894 revisions; 18,129 accruals declined because the mention did not
> bear the node's name). The typed Constellation's material holds the answer
> on 56.9% of the questions against 50.0% (72 gained, 3 lost), and its exact
> match goes from 44.0% to 48.2% (68 better, 26 worse, p = 2 × 10⁻⁵); the
> sources arm with the sentence from 46.7% to 50.2% (56 / 21). As on 2Wiki,
> the dates gain most: 27.2% → 39.2% (19 / 4), their ceiling 24.8% → 37.6%.
> Five passages, whose material accrual does not touch, answer 12 better and
> 17 worse in the second run of the evening. *Limits.* One reading model, one
> answering model, one sitting; the material is longer with accrual
> (SIZES); five passages still lead every Constellation arm on HotpotQA
> (54.6% against 50.2%); the unguarded accrual was not built on this corpus,
> and what the name guard withholds was not judged. *Decision.* By the
> consequence written first, PHX-1119's default stands on two corpora.

**Status:** 2026-11-28. Build from 14:47 to 20:07 UTC, identity checks by
20:14, the two answer runs from 20:14 to 21:12. PHX-1133 done.
**Instrument:** `scripts/mesh_qa_mesh_ingest.py --accrue-descriptions
--keep-identity-vector` (PHX-1121's named-kept build) from a snapshot of
`ddee0d3`, a reader that differs from the one that built `data/mesh-hotpotqa`
(`c190137`) by a comment; the result is `data/mesh-hotpotqa-named-kept`,
`IngestRunReport` `01M8HW9QXH4VM6HFVA6D3TN5JY`, status `partial` for the same
seven empty readings as PHX-1128's build. `scripts/mesh_identity_controls.py`
(PHX-1051's controls, alone and `--against data/mesh-hotpotqa`) and
`scripts/mesh_mention_audit.py collect --same-name` (PHX-1120's moved-mention
count). The answers: `scripts/mesh_qa_constellation.py` at `2fdedb3`, the
sampled 1,000 questions (seed 0), deepseek-chat named, no fallback, behind
the spend limit, temperature 0, SQuAD exact match against the answer key,
`gold_in_context` as each arm's ceiling, the exact two-sided paired sign test.
The build without accrual answered in PHX-1132's run
(`data/run_reports/qa_constellation/hotpotqa_1000_phx1132.json`, which also
answers that ticket's `_prior` arms), the accrual build in the run after it
(`hotpotqa_1000_phx1133_named_kept.json`, 3,000 answers, 0.80 USD), both with
the same passage vectors. Logs, controls, the audit items and the cells'
script: `data/run_reports/phx1133/`.

## The build

| | without accrual | with both guards |
|---|---:|---:|
| consolidated nodes | 62,892 | 62,892 |
| mention edges (link decisions) | 87,431 | 87,431 |
| mentions on another node than without accrual | — | **0** |
| labels whose mention count changed | — | 0 |
| nodes with accrued text | 0 | 6,857 |
| description revisions | 0 | 13,894 |
| accruals declined, mention does not bear the node's name | — | 18,129 |
| description length, median / mean characters | 85 / 90.8 | 92 / 108.3 |
| descriptions of 200 to 500 characters | 445 | 3,382 |
| typed relations | 81,029 | 81,029 |

The replay read the same 9,804 readings and found the same seven missing.
On 2Wiki (PHX-1121: 4,145 nodes, 6,986 revisions, all 43,118 link decisions
kept) the guards behaved the same way, on half as many mentions.

## What was measured

| arm | build | EM, all 1,000 | ceiling | EM, bridge (811) | ceiling there | EM, comparison (189) |
|---|---|---:|---:|---:|---:|---:|
| passages | without | 55.1 | 75.5 | 51.2 | 77.1 | 72.0 |
| passages | with | 54.6 | 75.5 | 50.6 | 77.1 | 72.0 |
| constellation_typed | without | 44.0 | 50.0 | 39.0 | 48.8 | 65.6 |
| constellation_typed | with | **48.2** | 56.9 | 43.9 | 56.5 | 66.7 |
| constellation_sources_yn | without | 46.7 | 60.7 | 41.8 | 60.4 | 67.7 |
| constellation_sources_yn | with | **50.2** | 64.9 | 46.1 | 65.1 | 67.7 |

**(1) Identity is left alone — met.** `collect --same-name` finds no moved
mention among the 87,431 (89 sit on a node no link decision minted and are
counted as not moved, by the audit's rule).

**(2) The material holds more — met.** The typed Constellation holds the gold
on 569 questions against 500: 72 gained, 3 lost (p = 4 × 10⁻¹⁸). The sources
arm with the sentence 649 against 607 (54 / 12).

**(3) The answer gains — met.** The typed Constellation, accrual build against
the build without it: 68 better, 26 worse (p = 2 × 10⁻⁵), +4.2 points. On the
811 bridge questions 56 / 16, on the 189 comparisons 12 / 10. The sources arm
with the sentence: 56 / 21 (p = 8 × 10⁻⁵), +3.5.

By answer kind, the same arm on the two builds:

| arm | kind | n | EM without → with | better / worse | ceiling without → with |
|---|---|---:|---|---|---|
| constellation_typed | entity | 812 | 43.5 → 46.4 | 43 / 19 (p = 0.003) | 57.4 → 63.5 |
| constellation_typed | date | 125 | 27.2 → 39.2 | 19 / 4 (p = 0.003) | 24.8 → 37.6 |
| constellation_typed | yes/no | 63 | 84.1 → 88.9 | 6 / 3 | — |
| constellation_sources_yn | entity | 812 | 45.1 → 48.0 | 42 / 18 (p = 0.003) | 66.4 → 70.6 |
| constellation_sources_yn | date | 125 | 36.8 → 44.8 | 12 / 2 (p = 0.013) | 49.6 → 54.4 |

Where the gain lies, for the typed Constellation: where only the accrual
build's material holds the answer (72 questions) 25 / 2; where both hold it
(497) 33 / 12 (p = 0.003); where neither does (428) 10 / 9. Most of the gain
follows the ceiling, and some of it comes where both materials already held
the answer.

**The control.** Five passages read the same text on both builds — their
ceiling is identical question for question — and answered in two runs of the
same evening: 913 of the 1,000 answers are the same string, and exact match
differs on 29 questions, 12 / 17 (p = 0.46). The typed Constellation's 94
discordant questions are three times that.

## Against 2Wiki

| | 2Wiki (PHX-1121, named-kept) | HotpotQA (here) |
|---|---|---|
| typed Constellation, EM | 47.1 → 53.3 (94 / 32) | 44.0 → 48.2 (68 / 26) |
| its ceiling | 61.0 → 64.8 | 50.0 → 56.9 |
| dates, EM | 13.0 → 24.1 (7 / 1) | 27.2 → 39.2 (19 / 4) |
| mentions moved | 0 of 43,118 | 0 of 87,431 |

The two sittings are different in time, corpus and pool; the figures sit side
by side, not paired.

## What this changes

- **PHX-1119.** By the consequence written into PHX-1133 before any answer,
  the default it proposes — accrual on, with both guards — stands on two
  corpora. PHX-1119's own acceptance (the default in the reader, the replay
  and the harness, the demo rebuilt and its counts corrected, the fresh-clone
  probe green, a flag that keeps the off arm reproducible) is its own change.
- **The documents** that said the guarded accrual waits on a second corpus —
  README.md, llms.txt, AGENTS.md, `docs/AGENT_SELF_INTEREST.md` — say what it
  measured there.

## What this does not show

- **One sitting, one reading, one answering model.** The readings are the
  ones cached on 2026-08-15, replayed; the answers deepseek-chat's (served by
  deepseek-flash) of one evening.
- **Longer material.** SIZES. The ceiling moved with the length, and the gain
  where both materials hold the answer (33 / 12) is the part a longer text
  could also explain; the two are not separated here.
- **Five passages still lead.** On HotpotQA the passages arm answers 54.6%
  against the best Constellation arm's 50.2%; accrual narrows the distance,
  it does not change the order.
- **The unguarded accrual was not built on HotpotQA,** so whether the guards
  cost anything here, as they cost 2 points of ceiling on 2Wiki (64.8 against
  66.8), is not measured.
- **What the name guard withholds was not judged.** 18,129 accruals were
  declined because the mention's label was not the node's name; some of them
  were variant names of the same entity, and their text is not in the mesh.
- **`gold_in_context` is a string match,** and yes/no golds rarely stand in
  any material.

## How to re-run

```bash
# the build, from the cached readings, no model call
.venv/bin/python scripts/mesh_qa_mesh_ingest.py --dataset hotpotqa \
  --root data/mesh-hotpotqa-named-kept --cache-dir data/raw/qa_bench \
  --accrue-descriptions --keep-identity-vector
# identity
.venv/bin/python scripts/mesh_identity_controls.py --root data/mesh-hotpotqa \
  --against data/mesh-hotpotqa-named-kept --dataset '' --json controls_diff.json
.venv/bin/python scripts/mesh_mention_audit.py collect --a data/mesh-hotpotqa \
  --b data/mesh-hotpotqa-named-kept --dataset hotpotqa --same-name --out audit_items.jsonl
# the accrual build's answers (the build without accrual: PHX-1132's run)
THEOGONY_LLM__PROVIDER=deepseek THEOGONY_LLM__MODEL_ID=deepseek-chat \
  .venv/bin/python scripts/mesh_qa_constellation.py --root data/mesh-hotpotqa-named-kept \
  --dataset hotpotqa --arms passages,constellation_typed,constellation_sources_yn \
  --passage-vectors data/mesh-hotpotqa/passage_vectors.npy \
  --out data/run_reports/qa_constellation/hotpotqa_1000_phx1133_named_kept.json
```

The three expectations from the two run files, with no import from the
repository:

```python
import json
from math import comb

def rows(path):
    return {(r["qid"], r["arm"]): r for r in json.load(open(path))["answers"]}

off = rows("data/run_reports/qa_constellation/hotpotqa_1000_phx1132.json")
on = rows("data/run_reports/qa_constellation/hotpotqa_1000_phx1133_named_kept.json")
Q = sorted({q for q, _ in on})

def sign(b, w):
    return min(1.0, 2 * sum(comb(b + w, i) for i in range(min(b, w) + 1)) / 2 ** (b + w))

arm = "constellation_typed"
held = lambda R: sum(bool(R[(q, arm)]["gold_in_context"]) for q in Q)
print("(2) holds", held(on), "against", held(off))
b = sum(on[(q, arm)]["em"] > off[(q, arm)]["em"] for q in Q)
w = sum(on[(q, arm)]["em"] < off[(q, arm)]["em"] for q in Q)
print(f"(3) {b} / {w}, p = {sign(b, w):.2g}")
```
