# The model behind the name (PHX-1125)

> **Abstract.** *Question.* Every answer, judgment and reading in the 2Wiki
> and HotpotQA record names `deepseek-chat`. Is that one model? *Method.*
> DeepSeek's API change log, read on 2026-11-29, set against the dates of the
> record's sittings. *Result.* It is one name, and at least two models stood
> behind it during the record:
> - From 2026-04-24 the change log maps `deepseek-chat` to the non-thinking
>   mode of `deepseek-v4-flash`, and announces the name's discontinuation for
>   2026-07-24.
> - After that date the log says nothing about where `deepseek-chat` points.
>   The model it would most plausibly reach, Flash, was re-trained on
>   2026-07-31, replaced by V4.1 Flash on 2026-09-10 and upgraded to
>   V4.1-Flash-1017 on 2026-10-17.
> - Since 2026-11-10 the responses name `deepseek-flash`.
>
> Three comparisons in the record span the 2026-10-17 upgrade, and each moved:
> - the comparison chains, "ahead in September, level in October";
> - the yes/no collapse, which shrank from 37% to 55.5% in an unchanged arm;
> - the passages arm, 62 / 38 between the two sittings.
>
> One movement has no entry in the log: on 2026-11-29 the typed arm on
> `data/mesh-2wiki-off` answered 27 / 9 better than in PHX-1121's sitting the
> day before. *Decision.* Measurements keep asking for `deepseek-chat` while
> it answers. Every answer now records the model the response names, and the
> pairing script refuses two runs served by different models. *Limits.* The
> change log is DeepSeek's word, and where `deepseek-chat` pointed after
> 2026-07-24 is undocumented. Runs before PHX-1125 record only the name asked
> for, and those since PHX-1124 (2026-11-10) also the preflight's served
> model.

**Status:** 2026-11-29. PHX-1125 done. No model was called for this etappe.
**Instrument:** <https://api-docs.deepseek.com/updates>, read on 2026-11-29.
The dates of the record's sittings come from each etappe's status line, or,
where it has none, from the commit that added the etappe.

## What the change log says

| date | entry | what it does to the names |
|---|---|---|
| 2025-12-01 | DeepSeek-V3.2 | `deepseek-chat` and `deepseek-reasoner` upgraded to V3.2 |
| 2026-04-24 | DeepSeek-V4 | `deepseek-chat` → V4-Flash non-thinking, `deepseek-reasoner` → its thinking mode; both names to be discontinued on 2026-07-24 |
| 2026-07-31 | V4-Flash update | `deepseek-v4-flash` re-trained as V4-Flash-0731 |
| 2026-08-13 | V4-Pro GA | thinking effort levels for V4-Pro and V4-Flash; no name re-routed |
| 2026-09-10 | V4.1-Flash release | `deepseek-flash` names V4.1 Flash; `deepseek-v4-flash` routed to it |
| 2026-10-17 | V4.1-Flash-1017 | V4.1 Flash upgraded; `deepseek-flash` reaches the new model |
| 2026-11-13 | application APIs | features for `deepseek-flash`; no model change |

Nothing in the log says where `deepseek-chat` points after 2026-07-24, or
whether it was ever switched off. It still answers. A call on 2026-11-10 came
back naming `deepseek-flash` (PHX-1124), and so does every preflight since.

## The record's sittings, by date

| etappe | sittings | what the change log says served the name then |
|---|---|---|
| `qa_benchmark.md` | 2026-07 (added 07-19) | V4-Flash non-thinking (the log's 04-24 mapping, until 07-24) |
| `hipporag_answers.md`, `answer_quality.md` | 2026-08 (added 08-26 to 08-28) | undocumented; Flash was re-trained on 07-31 |
| `consolidation.md` | 2026-08 (added 08-31) | undocumented (answers); adjudication was `claude-sonnet-4-6` |
| `contradiction.md` | 2026-09-12 | undocumented; V4.1 Flash had replaced V4 Flash on 09-10 |
| `qa_constellation.md`, `gold_aliases.md` | 2026-09-16 | as above |
| `mesh_over_mcp.md` | 2026-10-17 (readings recorded earlier) | the day of the 1017 upgrade |
| `yes_no_and_sources.md` | 2026-10-19, two runs | undocumented; after the 10-17 upgrade |
| `description_accrual.md` | 2026-10-26 | as above |
| `mention_audit.md` | 2026-11-07 | as above |
| `accrual_guards.md` | 2026-11-08, 2026-11-28 | as above; responses name `deepseek-flash` from 11-10 |
| `question_types.md` | 2026-11-11, from runs of 09-16 and 10-19 | the runs span the 10-17 upgrade |
| `question_types_hotpotqa.md` | 2026-11-12 | after the upgrade |
| `fair_passages_and_prior.md`, `accrual_hotpotqa.md` | 2026-11-28 | as above |
| `accrual_equal_length.md`, `accrual_equal_length_2wiki.md` | 2026-11-29 | as above |

A comparison within one sitting is a comparison of one model, whatever stood
behind the name. A comparison across sittings is a comparison of one name.

## Where the record compares across the upgrade

- **The comparison chains** (`question_types.md`). The typed Constellation was
  ahead in the September sitting and level in the October one. The record
  read that as no steady difference. The two sittings fall on either side of
  the 2026-10-17 upgrade.
- **The yes/no collapse** (`yes_no_and_sources.md`). The September collapse
  to 37% had shrunk to 55.5% in the unchanged arm by October; the prompt
  sentence then repaired what remained. The arm did not change between the
  runs, and the model behind the name may have.
- **The passages arm on 2Wiki** (PHX-1127). Between September and October it
  moved 62 / 38 over the whole set, which PHX-1110 had already put down to the
  model behind the name. The change log is consistent with that reading.
- **The day after PHX-1121** (`accrual_equal_length_2wiki.md`). The typed arm
  on `data/mesh-2wiki-off` answered 27 / 9 better on 2026-11-29 than on
  2026-11-28, on identical ceilings. No log entry falls between the two days,
  so this one is either chance or a change the log does not record.

None of these readings is withdrawn here. Each now carries the date of its
sittings, and a reader can see which comparisons are of one model.

## The decision

Measurements keep asking for `deepseek-chat` while it answers, for three
reasons:
- The record's instrument is the name's non-thinking mode.
- A request for `deepseek-flash` may choose another mode by default. The
  2026-08-13 entry gives V4-Flash thinking levels, and what the bare name
  selects is not stated.
- A change of name would itself be a change of instrument.

What changes is the record:
- Every answer of `scripts/mesh_qa_constellation.py` and
  `scripts/mesh_qa_answers.py` now records `served_model`, the model the
  response names, beside `model`, the name asked for.
- The run file counts them under `served_by_answer`.
- The mention audit's judge records it per verdict.
- `scripts/mesh_qa_pair_runs.py` refuses two runs whose answers were served by
  different models. It warns when a run is older and does not say.

When `deepseek-chat` stops answering, the switch to `deepseek-flash` comes
with a calibration sitting first: both names on the same questions, before
any comparison across the switch.

## Limits

- **The change log is DeepSeek's account**, and it is silent on the name the
  record uses after 2026-07-24. The middle column of the sittings table says
  what the log implies, not what was observed.
- **Older runs cannot be re-read for the served model.** Before PHX-1124 the
  providers stored the name asked for. From PHX-1124 to PHX-1125 only the
  preflight's served model was stored, once per run.
- **The 27 / 9 has no explanation here.** Chance among the run-to-run
  comparisons made so far, or a change the log does not show; the next
  sitting that answers the same arm will say more.

## How to re-run

Read <https://api-docs.deepseek.com/updates> and compare its dates with the
sittings table. For a new run:

```bash
.venv/bin/python - <<'EOF'
import json
run = json.load(open("run.json"))
print(run["answered_by"], run.get("served_by_answer"))
EOF
```
