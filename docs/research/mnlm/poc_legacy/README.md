# MNLM PoC — Generation-1 (LEGACY)

> **Status: superseded.** This proof-of-concept ran under the **pre-MESH** substrate doctrine — single embedding per node, string-typed edges, the strict "no text in mesh" rule that prohibited any descriptive metadata, no frame vectors, no eager-linking discipline, no source-anchor entities. That doctrine has been replaced by the [MESH triplet](../../../MESH_SUBSTRATE.md): two-tier nodes with multiple per-node vectors, edges with optional semantic descriptors, frame-sensitive polarity, eager identity when Q-ID / description / structural signals are decisive. The new PoC continues under [`../poc_mesh/`](../poc_mesh/README.md).
>
> **Status note (2026-12-28, [PHX-1151](../../../../phoenix-backlog/PHX-1151.yaml)): the falsifier results in this directory were never measured.** Until this date this page called them "the three-stage falsifier evaluations" and the report "what the Gen-1 PoC achieved". No model output was read or rated for any of the three. Two of the result files are reproduced exactly by the evaluators without a model, and the third by a unit test's fixture. **None of these figures is a baseline.**
>
> | File | What it is | Measured? |
> |---|---|---|
> | `mini_dbb20_results.json` (55%, 22 of 40) | The evaluator predicts a direction from the parity of the number of primitives; the runner returned a placeholder with none, so every prediction is `a_to_b`. The figure is how often `a_to_b` stands in the answer key. | **No** |
> | `mini_musique_results.json` (66%, 33 of 50) | Each answer drawn at random, right with probability 0.7; the gold answers are placeholders. | **No** |
> | `mini_monkey3_results.md` (1.60 of 3) | The fixture of `tests/mnlm/test_monkey3.py`: `pid % 4` and `(pid + 1) % 4`. The two raters are not people. | **No** |
> | `mini_monkey3_rating_sheet.md` | The blank form. | Never filled in |
> | `poc_run_report.md` | The template of the report. | Never filled in |
> | `phase_b_reward.jsonl`, `poc_reward_curve.png` | The candidates were drawn at random, their rank computed by a formula (`50 − 3·edges − 10·mean confidence`) with no Spreading Activation, and the trained parameters were never read when sampling. The curve is flat (−44.1 to −44.0) and could not rise. | **No** |
> | `phase_a_loss.jsonl`, `phase_a_output.log` | A real trace of the training code. Every sample's class label was the same constant and the regression target was a node's embedding that stood in the input, so the loss falls to near zero without showing anything about binding or retrieval. | Yes, and it shows only that the code trains |
> | `poc_pipeline_trace.json` | The base model, Qwen2.5-1.5B-Instruct, answering one prompt. No mesh, no projector, no `MeshDelta`: not the end-to-end trace the brief asks for. | Yes, a smoke test of the base model |
> | `corpus_200.json`, `crawl_log.jsonl` | The article list and the log of the Kadmos v1 crawl: 181 articles completed, 32 failed attempts, 18.98 EUR as logged. | Yes |
>
> The `mesh_inputs/` directory (~500 MB of Kadmos-v1 JSON chunks) was deleted locally as part of the MESH pivot. It was the substrate data the Migration Plan §S6 explicitly discards as "structurally and qualitatively below what the doctrine expects". The chunks can be re-derived from `crawl_log.jsonl` if anyone needs them; nothing here points at them as a current dependency.
>
> **Do not build against the artefacts in this directory.** They reflect a doctrine that no longer holds. They are kept so that the record shows what was committed and what it was; there are no Gen-1 falsifier results.

## What the Gen-1 PoC was trying to falsify

Three stages, in order of difficulty:

1. **DBB-20** — does the graph projector learn directional binding from labelled subgraphs?
2. **MuSiQue** — does the substrate support multi-hop question-answering above a flat RAG baseline?
3. **Monkey-3** — does the MNLM produce cross-domain emergent inference (knowledge that is not in any individual source paragraph but follows from the graph structure)?

None of the three was measured (see the table above).

## What carries forward to `poc_mesh/`

- The three-stage falsifier idea (DBB → MuSiQue → Monkey-3) is the right shape and survives.
- The corpus of 200 Wikipedia articles is a reasonable size for a fresh PoC; whether the same corpus is used or a new one is operator discretion.
- The Phase-A / Phase-B training shape (representation pretraining → Micro-GRPO with SA-alignment) survives in concept.

## What does NOT carry forward

- Single embedding per node. Replaced by multi-vector nodes (semantic + frame + structural + temporal + description).
- String-typed edges as the retrieval primitive. Replaced by quantitative edge tensor (weight + decay_tier + frame_consistency) with optional semantic descriptors.
- "No text in mesh" treated as "no text at all". Replaced by "no raw source text on the retrieval hot path; descriptions and descriptors are explicitly permitted as agent-readable metadata".
- The frozen `KnowledgeNode` / `Layer` / `NodeType` / `EpistemicStatus` schema. Replaced by `ChunkNode` / `ConsolidatedNode` with `consolidation_tier`, `is_candidate`, `is_anchor`, `is_source_anchor` discrete flags.

See [`../../MESH_SUBSTRATE.md`](../../../MESH_SUBSTRATE.md) for what the new substrate actually requires, and [`../../MESH_MIGRATION_PLAN.md`](../../../MESH_MIGRATION_PLAN.md) for how the codebase migrates.
