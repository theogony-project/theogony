# Name anchors for long names and any script (PHX-1142)

> **Abstract.** *Question.* PHX-1140 traced the 58 2Wiki answers that only
> eight seeds' material held. In every case the answer was one of the two
> entities the question names, and the name anchors had not read it: 38
> names are longer than three words, and 12 carry letters outside A–Z. Do
> anchors that read spans of up to six words, in any script, help?
> *Method.* Two options, `name_anchor_max_span=6` and `name_anchor_unicode`,
> against the defaults. The typed Constellation at `k_seeds=1` on the sampled
> 1,000 questions of the 2Wiki and HotpotQA meshes: first the material with no
> model call, then one answer sitting per mesh with deepseek-chat. Four
> expectations were committed before any count. *Result.*
> - **2Wiki, material:** the wider anchors' material holds the gold on 666
>   questions against 610, with 56 gained and none lost (p = 3 × 10⁻¹⁷).
> - **2Wiki, answers:** 52.0% against 48.2% exact match (64 / 26,
>   p = 8 × 10⁻⁵), almost all on the questions that name their answer
>   (58 / 24).
> - **HotpotQA:** the change reaches few questions, 7 / 0 in material and
>   14 / 11 in answers. Both "not behind" expectations are undecided, under
>   the fifty discordant questions the rule asks for.
>
> No question lost the gold on either mesh. *Decision.* By the consequence
> written first, the wider anchors stay an option, because two of the four
> expectations are undecided. PHX-1143 meant to confirm on a fresh sample. Its
> seed drew the same 1,000 questions, so it is a second sitting on them: it
> agrees (2Wiki 64 / 19, HotpotQA 18 / 9, no material lost), and the default
> is left. Unseen questions are PHX-1144.

**Correction, 2026-11-30 (PHX-1140):** the abstract's counts of the 58 names do
not reproduce. 48 have more than three words (52 by the anchors' tokenizer),
not 38, and 11 carry letters outside A–Z, not 12; "O.K. Connery" is neither,
and is missed because its periods split it
([`seed_mechanism.md`](seed_mechanism.md)).

**Status:** 2026-11-29. Expectations committed in `15ddbb7`; the material
counted 16:28–16:35 UTC, the answers 16:35–16:45 UTC. PHX-1142 done, the
default unchanged.
**Instrument:** a snapshot of `15ddbb7`
(`data/run_reports/phx1142/code-15ddbb7`), with the retrieval of PRs #313 and
#314 and the harness of `main`. Two scripts, both in the gitignored `data/`:
- **Material:** `data/run_reports/phx1142/anchors_ceiling.py`, which calls
  `build_qa_jobs(..., k_seeds=1)` with and without the options.
- **Answers:** `scripts/mesh_qa_constellation.py --arms constellation_typed`,
  once with and once without `--name-anchor-span 6 --name-anchor-unicode`.

The answers ran with deepseek-chat named, no fallback and behind the spend
limit. The sampled 1,000 questions (seed 0) were scored by SQuAD exact
match, and the comparisons use the exact two-sided paired sign test. Four
runs, 4,000 answers, none empty, 0.23 USD:
`data/run_reports/qa_constellation/{2wiki,hotpotqa}_1000_phx1142_{narrow,wide}.json`.
Each run's ceilings agree with the material count on all its 1,000
questions.

## The expectations

Committed in `15ddbb7`. "Wide" is span 6 with any script, "narrow" the
defaults.

1. On 2Wiki the wide anchors' material holds the gold on more questions:
   ahead at p < 0.05. Contradicted if not.
2. On HotpotQA it is not behind: contradicted if behind at p < 0.05; met if
   not with at least fifty discordant questions; undecided under fifty.
3. On 2Wiki the wide anchors answer better: ahead at p < 0.05. Contradicted
   if not.
4. On HotpotQA they do not answer worse, by the rule of (2).

## The results

| | narrow | wide | wide only / narrow only (or better / worse) | p | verdict |
|---|---:|---:|---:|---:|---|
| 2Wiki, material holds | 610 | 666 | 56 / 0 | 3 × 10⁻¹⁷ | (1) met |
| HotpotQA, material holds | 500 | 507 | 7 / 0 | 0.016 | (2) undecided (7 pairs) |
| 2Wiki, EM | 48.2 | 52.0 | 64 / 26 | 8 × 10⁻⁵ | (3) met |
| HotpotQA, EM | 43.9 | 44.2 | 14 / 11 | 0.69 | (4) undecided (25 pairs) |

By the dataset's pools, read after the fact:

| mesh, pool | n | material, narrow → wide | EM, narrow → wide | better / worse |
|---|---:|---|---|---:|
| 2Wiki, not naming the answer | 521 | 296 → 301 (5 / 0) | 29.8 → 30.5 | 6 / 2 |
| 2Wiki, naming it | 479 | 314 → 365 (51 / 0) | 68.3 → 75.4 | 58 / 24 |
| HotpotQA, bridge | 811 | 396 → 401 (5 / 0) | 39.2 → 39.1 | 7 / 8 |
| HotpotQA, comparison | 189 | 104 → 106 (2 / 0) | 64.0 → 66.1 | 7 / 3 |

The wider anchors gain where a question names a long or non-ASCII entity, as
2Wiki's comparison questions do: film titles, foreign names. HotpotQA's
questions rarely name such an entity, so the change barely reaches them. It
never cost the gold in material: no question on either mesh lost it, in
2,000 question-settings.

## What this changes

- By the consequence written first, the wider anchors stay an option:
  `retrieve(name_anchor_max_span=6, name_anchor_unicode=True)`, or
  `scripts/mesh_qa_constellation.py --name-anchor-span 6
  --name-anchor-unicode`. The reason is that (2) and (4) are undecided.
- The rule asked a "not behind" of at least fifty discordant questions, and a
  change that reaches 7 HotpotQA questions cannot meet it. That is a limit of
  the rule for sparse changes, not evidence against the change; this sitting
  cannot make it more than that. PHX-1143 measures it again on a fresh
  sample, with expectations written for a sparse change: a bound on losses
  instead of a count of pairs.

## The second sitting (PHX-1143)

PHX-1143 committed four expectations for a fresh sample (sampling seed 1):
the 2Wiki gains again, and on each mesh a bound of ten on the questions the
wider anchors cost, in material and in answers. The loader returned the same
1,000 questions on both meshes. The cached sets hold exactly the questions
the meshes were read for, so no other sample exists without reading new
passages.

| | narrow | wide | gained / lost (or better / worse) |
|---|---:|---:|---:|
| 2Wiki, material | 610 | 666 | 56 / 0 (identical: deterministic) |
| HotpotQA, material | 500 | 507 | 7 / 0 |
| 2Wiki, EM | 48.0 | 52.5 | 64 / 19 (p = 7 × 10⁻⁷) |
| HotpotQA, EM | 43.4 | 44.3 | 18 / 9 (p = 0.12) |

All four bounds are met as figures. The consequence assumed an independent
sample, though, and this is the same one. The default is therefore left, and
the wider anchors stay an option with two answer sittings that agree.

## Limits

- **One sitting per mesh, one answering model.** The narrow runs answer as
  before: 48.2 on 2Wiki against 48.5 and 48.9 in the two sittings before,
  43.9 on HotpotQA against 44.0.
- **One setting.** Span 6 and any script together; the two options were not
  separated, and no other span was tried.
- **The same questions PHX-1140 was traced on.** The 2Wiki gain is measured on
  the sample whose losses suggested the change; PHX-1143's fresh sample is
  the test that is not.
- **The pools are read after the fact.**

## How to re-run

```bash
C=data/run_reports/phx1142/code-15ddbb7
for pair in "2wikimultihopqa data/mesh-2wiki 2wiki" "hotpotqa data/mesh-hotpotqa hotpotqa"; do
  set -- $pair
  PYTHONPATH=$C/src .venv/bin/python data/run_reports/phx1142/anchors_ceiling.py $1 $2 \
    data/run_reports/phx1142/anchors_$3.json
  for setting in narrow wide; do
    extra=""; [ $setting = wide ] && extra="--name-anchor-span 6 --name-anchor-unicode"
    PYTHONPATH=$C/src THEOGONY_LLM__PROVIDER=deepseek THEOGONY_LLM__MODEL_ID=deepseek-chat \
      .venv/bin/python $C/scripts/mesh_qa_constellation.py --root $2 --dataset $1 \
      --arms constellation_typed $extra --out data/run_reports/qa_constellation/$3_1000_phx1142_$setting.json
  done
done
```
