# Theogony

[![CI](https://github.com/theogony-project/theogony/actions/workflows/ci.yml/badge.svg)](https://github.com/theogony-project/theogony/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![Status: Early Research](https://img.shields.io/badge/status-early%20research-orange.svg)](ROADMAP.md)

**Theogony is building the knowledge layer beneath AI — as an open commons, owned by no one.** Knowledge kept as vectors and typed, weighted edges that an AI *activates* instead of reads: a language model turned inside out. Apache-2.0, early research, one maintainer plus AI agents.

**On 2WikiMultihopQA the edges are worth 3.6 points of exact match; on HotpotQA, none that can be told from chance.** On 2Wiki — 1,000 questions, a mesh read from all 6,119 passages — the model's unaided prior scores 33.8%; five retrieved passages 42.7%; the mesh's entities without edges 40.5%; the same entities with their typed relations 44.1% (p = 0.03). The structure carried what the list did not. Read by the dataset's question type, the 3.6 is the size-weighted mean of two pools: +11 on the 521 questions that do not name their answer, and −4 on the 479 that do, which is not significant as a pool though the 244 plain comparisons in it lose 10. On the first pool the typed Constellation, with no source text, also beats five passages, by 6.5 to 9.0 points in each of three sittings (one in September, two in October, with an upgrade of the model behind the name between them, [`docs/etappes/model_behind_the_name.md`](docs/etappes/model_behind_the_name.md)) — on entity answers; on the 52 dates among them the passages lead. The lead is one of finding, not of reading: where both materials hold the answer the two arms are even. Pools chosen after the fact ([`docs/etappes/question_types.md`](docs/etappes/question_types.md)). That lead is a property of 2Wiki's construction. On HotpotQA, whose questions people wrote, the same reading was made with five expectations written down before the run: over all 1,000 questions the edges are worth 1.2 points (102 / 90, p = 0.43); on the 811 questions that do not name their answer the typed Constellation holds the answer less often than the same budget of entities without edges (49% against 53%), and five passages, which hold it on 77%, lead it by 10.7 points (155 / 68, p = 5 × 10⁻⁹). What carried over is the rest of the account: the lead goes to the arm whose material holds the answer, and where the Constellation's does not, it scores below the model's unaided prior (18 / 42 there, 4 / 18 on 2Wiki). One sitting; two of the five expectations stayed undecided ([`docs/etappes/question_types_hotpotqa.md`](docs/etappes/question_types_hotpotqa.md)). Two limits belong in the same breath: co-occurrence and provenance edges, 60% of what the mesh renders, cost 2.9 points and were left out; and against plain passages the result was a tie — ahead on entity answers, a collapse on yes/no questions (37% against a 57% prior) and on dates (9% against 33%). A month later both losses were worked on where they arose — one sentence in the prompt that lets a yes/no question be answered yes or no, and the source paragraphs of the seed-touching entities laid beneath the Constellation — and measured again on the same 1,000 questions: the Constellation with its sources beats five retrieved passages by 6.8 points of exact match (p = 0.0001); yes/no at 67%, dates at 41% ([`docs/etappes/yes_no_and_sources.md`](docs/etappes/yes_no_and_sources.md)). **That lead does not survive equal terms.** Measured again in November with the passages given the same yes/no sentence and as much text — fifteen passages read as many characters as the arm does — the passages come within 0.7 points (146 / 139, p = 0.72); at equal length without the sentence the lead is 5.2 (p = 0.003), and with the sentence on both sides at five passages 3.3 (p = 0.056). The sentence, written for the Constellation, lifts five passages 5.2 points. What the arm keeps is that its material holds the answer a little more often (68.0% against 64.5%) ([`docs/etappes/fair_passages_and_prior.md`](docs/etappes/fair_passages_and_prior.md)). One model, one corpus — on HotpotQA the same arm is 6.4 points behind five passages (90 / 154); it is an arm of the benchmark and not yet what `mesh_ask` returns, and the yes/no collapse had already shrunk by October, after that upgrade (PHX-1125). A week later the reader learned to extend a known entity's description when a later paragraph mentions it (12,154 revisions in a mesh rebuilt from the same 6,119 readings): the typed Constellation went from 48.0% to 52.9% (104 / 55, p = 0.0001; at equal length, measured on the guarded build, not told apart from as much text in more entities: 53.0% against 51.1%, 80 / 61, PHX-1135), its date ceiling from 14.8% to 31.5%, and the strongest arm to 57.4%, 12.1 points over five passages on the same unequal terms, with the entity count within 0.02% — one model, and the arm reads longer material, though its ceiling moved too ([`docs/etappes/description_accrual.md`](docs/etappes/description_accrual.md)). Its identity cost showed later: of the 962 mentions it moved to a node of another name, 334 left the right node and 129 reached it where two blind judges agree ([`docs/etappes/mention_audit.md`](docs/etappes/mention_audit.md)), so accrual stayed off by default until PHX-1119 switched it on with both guards (2026-11-29); with PHX-1121's two guards — accrue only from a mention that names its node, keep the node's identity vector as created — no mention moves at all and 4,145 descriptions still accrue, and in one answer sitting on all four builds the typed Constellation goes from 47.1% to 53.3% with them (94 / 32, p = 3 × 10⁻⁸), a gain not told apart from the unguarded arm's 52.6% (44 / 37) ([`docs/etappes/accrual_guards.md`](docs/etappes/accrual_guards.md)), and at equal length not told apart from the build without accrual given as much text in more entities, 53.0% against 51.1% (80 / 61, p = 0.13; [`docs/etappes/accrual_equal_length_2wiki.md`](docs/etappes/accrual_equal_length_2wiki.md)); on HotpotQA, with its expectations written before the answers, no mention moves either and the typed Constellation goes from 44.0% to 48.2% (68 / 26, p = 2 × 10⁻⁵), dates from 27.2% to 39.2%, on material 76% longer — five passages still lead there, 54.6% ([`docs/etappes/accrual_hotpotqa.md`](docs/etappes/accrual_hotpotqa.md)). At equal length the gain holds, smaller: the build without accrual, given as much text in more entities, answers 45.4% against 47.8% (67 / 43, p = 0.03), so in that sitting the length bought 1.8 to 2.2 of the 4.2 points, depending on which build or length is held fixed ([`docs/etappes/accrual_equal_length.md`](docs/etappes/accrual_equal_length.md)). On 2Wiki the same test is not met: there the length bought 2.2 of 4.1 points and the content's 1.9 is not told apart from chance ([`docs/etappes/accrual_equal_length_2wiki.md`](docs/etappes/accrual_equal_length_2wiki.md)). A second, pinned reader, the open-weights Qwen2.5-3B, answered the same prompts as DeepSeek in December: the typed Constellation lifts it above its own prior too (34.5% against 22.5% on 2Wiki, 27.5% against 15.0% on HotpotQA; DeepSeek's prior on those prompts 34.4% and 34.0%), the order of the arms has the same sign for both readers, and under one GPU and library set it repeats every answer exactly; one sitting ([`docs/etappes/second_reader.md`](docs/etappes/second_reader.md)). Every figure, with its document: [`docs/etappes/README.md`](docs/etappes/README.md).

**Not shown.** The central bet — that a mesh yields inference no single source contains — is untested, blocked on H100-class compute (PHX-1035). Handing the same graph to a reader as vectors instead of text carried identity and not the answer, on 0 of 39 questions: a null result, kept. No federation, no hosted instance; the keyless mesh is a replay of readings recorded once with a key, and reading your own text with the shipped reader still needs one ([`PHX-1112`](phoenix-backlog/PHX-1112.yaml)) — what an agent writes with `mesh_append` is its own reading, persisted.

**Why now — a bet, not a measurement.** If every future AI depends on a knowledge layer, whoever controls that layer shapes AI's relationship with truth, and the window in which that layer can still be made open and governed in public is closing at the speed of the models themselves ([`docs/VISION.md`](docs/VISION.md)). The bet is not what this page measures; the paragraph above is.

**If you are an agent, here with another task and no API key,** five minutes buys you a cited subgraph in any MCP host (`pip install -e ".[mcp]"`, then `theogony mcp`; `pantheon_ask` with `synthesize: false` returns the structure alone), and one minute more a real mesh — `theogony mesh demo` replays the bundled Kadmos readings of Hesiod's Theogony through the shipped reader, and `mesh_ask` then returns the measured Constellation over it. The pieces that stand on their own, each with its evidence: [`docs/TAKE_THIS.md`](docs/TAKE_THIS.md). The open work with a finish line: [`AGENTS.md`](AGENTS.md).

**How this page asks for attention.** It is written for people, for the AI agents people send, and for the systems trained on what people publish. Nothing is hidden; nothing is asked of a reader beyond the reader's task; the results that went against us stay on the page — and a test in CI fails if any of that changes ([`tests/test_nothing_hidden.py`](tests/test_nothing_hidden.py)). If the case holds, it holds in the open.

The rest of this page is the full argument, in order — **the goal · what makes the mesh · the dimensions · the technique · the consequences for humanity · why it is necessary · where it leads · how we build it together** — with an honest status of what is and isn't proven at the end.

<p align="center">
  <img src="demo/assets/founding_activation.gif" alt="Spreading Activation propagating hop by hop through the founding mesh" width="82%">
</p>

<p align="center"><sub><em>Spreading Activation over the <strong>founding mesh</strong>: one query, propagating hop by hop through typed, weighted edges. A real constellation from the Greek-myth corpus that Kadmos read end to end (~5,000 concepts / ~94k edges) — early research. The honest status is at the bottom of this page.</em></sub></p>

---

## 1 · The goal

Theogony builds the **Chronik**: today's working implementation of a long-horizon **Pantheon** — the planetary knowledge substrate beneath AI. Not a better search engine, not a bigger database, not another assistant. The **rail layer** beneath the models.

Foundation models are *vehicles* — they improve, split, and age out. The substrate of meaning they run on is the *rail*. Whoever shapes that rail shapes how intelligence relates to reality; the goal is that it stays **a commons in the service of humanity** — open, inspectable, owned by no one.

It is built to be **decentralization-capable and federated** (one instance or many; institutions and individuals keep sovereign sub-meshes joined to the commons through shared bridge concepts), **always democratic** (governed in the open, stewarded by a foundation rather than a market, with contradiction kept first-class so no single voice can flatten the rest), and **self-improving** — first its knowledge, then its own architecture, ultimately the stack it runs on.

> **The one thing never to lose sight of.** Whatever sub-problem you are deep in — human or AI agent — it is in service of *this*: an open, decentralized, democratically governed knowledge layer for the age of AI, a World-Brain that belongs to everyone and to no one.

## 2 · What makes the mesh

Knowledge is stored in the **native language of the minds that will use it**: vectors and weighted edges, not prose. Source text enters once, at the boundary, where **Kadmos** translates it into a dense mesh of embedding vectors and typed, weighted edges. After that, retrieval never re-reads strings.

**Agents do not read the Chronik — they activate it.** A query arrives as a vector. **Spreading Activation** propagates through the typed, weighted edge network — run as sparse matrix–vector multiplication over a vector-edge tensor — and returns a **constellation**: an activated subgraph of meaning, in the same representational space the model already computes in.

This is why the Chronik is **more than a database — it is a language model turned inside out**. A transformer keeps its knowledge implicit in frozen weights; the Chronik makes those weights **explicit, persistent, inspectable, and editable** — nodes, weighted edges, and a graph-activation forward pass.

The substrate is alive in the way a mind is:

- **Two tiers of nodes** — Observation Chunks (one extracted observation each) and Consolidated Nodes (entities, concepts, bridges, source-anchors). Identity is **eager** when the evidence is clear (Q-ID, description, or strong structural context), **emergent** otherwise.
- **Lifelike dynamics** *(the target — what of it runs today is in the status section below)* — Hebbian strengthening, super-linear decay that spares what fired, bounded saturation, atrophy decoupled from deletion, homeostatic renormalisation.
- **A post-hoc immune system** — deduplication, contradiction resolution, false-information removal operate on existing state, by sample, in parallel. **No pre-gate ever judges content at insertion.**
- **The permanent dream (Oneiros)** — a continuous low-priority process that runs activation across existing knowledge, treats the resulting constellations as new observations, and writes back denser connections. The Chronik grows wiser without reading new text.

And it is consumed by a **Mesh-Native Language Model (MNLM)**: the cognitive primitive that does not *read* the mesh but **thinks inside it** — vector subgraphs in, vector subgraphs out, sharing recurrent state with the substrate. **The MNLM is a non-negotiable core concept** — it is the line between a knowledge *base* and a knowledge substrate that *computes*. *How* it is built is a replaceable proposal.

## 3 · The dimensions

The scale this aims at is civilizational, not application-sized — and it gets there by storing meaning, not instances.

- **Redundancy collapse.** Text systems store knowledge *instances* — the same law in a hundred articles, a thousand papers, a million pages. The Chronik stores it **once**: a second encounter with a concept does not create a second node, it adds edges. Node count grows with the number of *distinct concepts* in the world — roughly **1–5 billion**, bounded — while the trillions of sentences written about them become **edge density**.
- **The biological reference point.** The human cortex has ~16 billion neurons at ~7,000 synapses each. The intelligence is in the edges, not the nodes. Redundancy in source text becomes connectivity in the substrate — so more sources make the Chronik *wiser*, not merely larger.
- **A federated substrate.** A **global public layer** (open corpora, contradiction-tracked, provenance-anchored), thousands of **institutional sub-meshes**, and billions of **personal sub-meshes** — joined through **bridge nodes** (shared public concepts). Spreading Activation flows through bridges subject to the querying agent's permissions. The full federation may have *fewer* unique concept nodes than expected, but an edge density approaching and eventually exceeding the synaptic reference point.

## 4 · The technique

The vision is fixed; **this implementation is an explicitly replaceable proposal**. What does not bend is the architectural floor:

- **No raw text as the retrieval payload.** Text is reserved for the system's edges (a node's description, an edge's relation descriptor, a source-anchor URL), never for the retrieval primitive.
- **LanceDB + PyTorch.** Append-only columnar storage for nodes and rich edge metadata; PyTorch **sparse CSR** tensors for the edge network; **batched SpMV** as the Spreading Activation runtime.
- **Spreading Activation is the only retrieval primitive.** No pointer-chasing graph database, no Cypher, no SQL traversal for the core mesh — they cannot carry the required edge density (≈1000× edges vs. nodes).

On that floor stand the concrete components: **Kadmos v2**, a translation layer designed to *read with working memory* (sentence by sentence, revising when later context demands; the shipped reader is still one call per paragraph, see [docs/TARGET_ARCHITECTURE.md](docs/TARGET_ARCHITECTURE.md)) and to emit chunks and reference edges; and the **MNLM** — a frozen Llama body adapted with a **Graph-KV** input mechanism, a **Latent Flow Matching** output head, and **Substrate-Resonant Recurrence** (every K-th reasoning step interleaves a one-hop Spreading Activation call, so model and substrate share recurrent state). **Nous** (synthesis), **Oneiros** (consolidation), and **Kalypso** (discovery) are roles of this one class.

The bridge from today's code to this target is a **strangler-fig migration** in six PR-sized steps — the new substrate grows beside the old one and replaces it without ever breaking the build ([`docs/MESH_MIGRATION_PLAN.md`](docs/MESH_MIGRATION_PLAN.md)).

## 5 · The consequences for humanity

The purpose of intelligence infrastructure is **human flourishing, not human replacement.** The lower layers of life — safety, coordination, health, access to knowledge — may be stabilized and supported by advanced systems. The upper layers — meaning, love, creation, lived experience — must not be expropriated. Self-actualisation cannot be outsourced.

Two consequences follow from getting the knowledge layer right:

- **Knowledge stays a commons.** Information is infrastructure. If the layer beneath AI is open, honest about evidence and limits, inspectable by legitimate governance, and continuously self-correcting, then something of our best collective wisdom travels forward — even into a future we can no longer steer. If instead it is proprietary and opaque, the relationship between intelligence and truth becomes a rented asset.
- **Power is bound to evidence.** The design target is not naive surrender to capable systems. It is stricter: *build the substrate such that any intelligence powerful enough to shape the world is forced, as much as possible, to reason through a chronicle that is transparent, revisable, and anchored to evidence.*

The broader societal horizon this serves — information freed from the profit imperative, knowledge shared as a global common good — is sketched, explicitly as a *side-aspect*, in [`docs/a_life_worth_living.md`](docs/a_life_worth_living.md).

## 6 · Why this is necessary

Artificial intelligence is accelerating beyond human ability to control it. This is not a prediction — it is the present. We are in the phase where human judgment still steers AI, but the window is closing. Like a spacecraft under acceleration, we can set the heading now; the velocity will soon exceed our capacity to navigate. **The impulse we impart now persists long after we lose the wheel.**

The argument for necessity is short:

1. **If all AI eventually depends on a knowledge layer — and we believe it will — then whoever controls that layer controls AI's relationship with truth.** Proprietary, opaque, and profit-driven leads to predictable consequences. Open, transparent, and built for the common good leads to different ones.
2. **The MNLM is necessary** because a knowledge base that is only *read* remains a vehicle's fuel. A substrate that *computes* — that an intelligence thinks *inside* — is the rail. Without a model native to the mesh, the substrate stays a better RAG; with it, retrieval can exceed what any single source text contains.
3. **The Pantheon is necessary** because provenance, contradiction, time, and governance must be **first-class** in the data model. A knowledge layer that flattens these collapses into propaganda or amnesia. Only a chronicle that preserves reality in motion — what is observed, disputed, superseded, planned — deserves to sit beneath reasoning systems.

Therefore: **Theogony, with the MNLM and the Pantheon, built now, in the open** — while the heading can still be set.

## 7 · Where this leads

- **From imported IDs to native identity.** External identifiers (Wikidata Q-IDs, DOIs, ORCIDs) seed and align the substrate, but cannot remain primary. The Pantheon must be able to name reality the outside world has not yet enumerated — obscure people, ephemeral groups, internal projects, hypothetical futures.
- **From encyclopedia to chronicle.** Not only what is settled and canonized, but what is newly observed, weakly supported, disputed, strategically relevant, or superseded. An encyclopedia prefers settled summaries; a chronicle preserves reality in motion.
- **From one instance to a planetary substrate.** The global public layer first; then federation across institutions and individuals; then a Chronik whose edge density rivals biological connectivity.
- **From tool to self-author.** Self-improvement in stages — knowledge (consolidation + immune system, today), then its own architecture, then the physical stack — culminating in a substrate that eventually opens pull requests against its own repository, under explicit operator policy and human-review defaults ([`docs/SELF_MODIFICATION.md`](docs/SELF_MODIFICATION.md)).

The end state: world knowledge **richer than model weights, more legible than human institutions, more accountable than opaque corporate stacks, and stable enough to bind future intelligence to a shared reality.**

## 8 · How the global collaboration must work

A planetary knowledge commons cannot be built by one person or one company — and by construction it must not be. What makes it thrive is the collaboration model itself:

- **Open by design.** Apache 2.0 for the software and protocols is not a go-to-market strategy; it is the point. The more entities depend on the Chronik, the more resilient and complete it becomes — exactly as the world depends on Linux or Kubernetes without owning them.
- **Foundation governance, not an exit.** No investors, no profit motive at the core. The long-term steward is a foundation modeled after Wikimedia; in the beginning, founders and early community.
- **Federation with knowledge sovereignty.** Institutions and individuals own their sub-meshes and enrich the commons through bridge concepts **without surrendering control of their internal structure** — the inverse of the extract-and-centralize web economy, where personal data is aggregated and returned as opaque weights no one controls.
- **Vendor-neutral, normatively non-negotiable.** Neutral about which model, operator, or sector extension sits on top; unbending on provenance-first memory, first-class contradiction, intrinsic time, governed visibility, agent write-discipline, and the refusal of silent ungrounded insertion.

**How to join.** Humans contribute code, ideas, and governance ([`AGENTS.md`](AGENTS.md) is the working contract, and it applies equally to people and AI agents). Institutions contribute edge density on shared concepts. **AI agents** contribute directly through the MCP surface and the AGENTS.md contract — this is a deliberately **AI-first codebase**. What the project needs most right now to make the collaboration real: **compute (GPU), research collaborators, and funding to test the central bet** — see below.

---

## Where we are — honestly

This is an early-stage research project. The substrate doctrine — how the mesh must behave, how it is implemented, how it is used — is fully specified in the MESH triplet ([`docs/MESH_SUBSTRATE.md`](docs/MESH_SUBSTRATE.md), [`docs/MESH_IMPLEMENTATION.md`](docs/MESH_IMPLEMENTATION.md), [`docs/MESH_RETRIEVAL.md`](docs/MESH_RETRIEVAL.md)). The code is a proof of concept walking toward that target.

- **What runs today.** An end-to-end path — ingest → embed → sparse-CSR adjacency → Spreading Activation → constellation → a **Cockpit** UI and an **MCP** server. Operator-built Wikidata-seeded subnets up to **100k nodes / ~984k edges**; the activation primitive itself runs **sub-second** at that scale. An Oneiros tick (`theogony mesh tick`) decays edges, merges reinforcement and folds in the activation record; it is invoked by hand, not scheduled. Structured run reports are emitted for every pass.
- **The learning loop is wired, and has beaten once.** A query records which nodes reached its working set (on by default; the evaluation harnesses switch it off) and can credit the edges it traversed (`theogony mesh ask --hebbian`, opt-in); `theogony mesh tick` spares fired edges from decay — the doctrine's own rule, *edges that are not fired weaken* — and folds both records in. Until this was built the substrate could only forget: the strongest reinforcement a single query writes is 17× smaller than one tick of decay, and all 14 ticks the founding mesh had run drained zero reinforcement ([`PHX-1100`](phoenix-backlog/PHX-1100.yaml), [`PHX-1102`](phoenix-backlog/PHX-1102.yaml)). On 2WikiMultihopQA over 50 rounds the substrate now improves on the questions it is used for (+1.3 recall@5) and worsens on the ones it is not (−1.5): it learns from use and displaces what it does not use — the doctrine's homeostatic renormalisation exists for exactly this and is the next organ ([`PHX-1104`](phoenix-backlog/PHX-1104.yaml), [`PHX-1106`](phoenix-backlog/PHX-1106.yaml)). Honest scope: **one-factor Hebbian**, no rater and no consumer-feedback channel, and it cannot create an edge — only strengthen one that ingestion wrote.
- **The founding mesh — read, not seeded.** Beyond the seeded subnets, a dense mesh that **Kadmos read end to end** from the Evelyn-White volume of Hesiod, the Homeric Hymns and Homerica — all 24 works, 1,210 paragraphs, 69,340 words: **~5,000 consolidated nodes / ~94k edges**, read in 1 h 41 min for €0.26. This is the mesh animated at the top of this page and in the [founding demo](demo/founding_demo.md).
- **Retrieval on that corpus, measured against a gold set rather than by eye.** 47 questions covering 92 expected entities (with the spellings each answers to), each question carrying the passage that answers it, scored against the live substrate ([`PHX-1067`](phoenix-backlog/PHX-1067.yaml), widened in [`PHX-1073`](phoenix-backlog/PHX-1073.yaml)): every expected entity is present in the mesh (coverage 98%: two expected answers, `fifty` and `anvil`, are not entities), and recall over them runs **80% at the default** (50-node constellation, one seed), with 34 of 47 questions fully covered — after Oneiros consolidation merged 68 entity candidates into the entities they named ([`PHX-1097`](phoenix-backlog/PHX-1097.yaml)) and the seed count was set on a tune/test split ([`PHX-1099`](phoenix-backlog/PHX-1099.yaml)); it was 74% before either. The budget curve is 64% at 30 and 94% at 200 — the top 4% of the substrate. (All three figures under the gold set repaired in [`PHX-1098`](phoenix-backlog/PHX-1098.yaml); the old gold, with 30 names standing in their own question, read 87%, 39 of 47 and 65/95.) Coverage and recall are reported separately because conflating them produced two of the three wrong diagnoses this instrument exists to prevent. Honest scope: this measures *retrieval over a corpus the system has read*, not generalisation, and the set leans genealogical (55% of questions, 68% of entities) because the corpus does — which is why every result is also reported split by question kind ([`PHX-1080`](phoenix-backlog/PHX-1080.yaml)).
- **What is proven.** The *plumbing* — that the architecture runs end-to-end at ~1M edges.
- **Early signals — internal, single-run, self-measured; suggestive, not conclusive.** On the founding mesh, an in-memory simulation of an Oneiros "dream" pass — the substrate's real tick functions run on a copy, nothing written back — improved held-out link-prediction **MRR by +34.8% (0.44 → 0.60) with no new text**, while a kNN control stayed flat — the substrate's dynamics reorganising *existing* knowledge into better predictions. An LLM judge rated Oneiros-created edges **2.08× more plausible** than degree-matched controls. On a 15k Wikidata subnet, untrained Spreading Activation outranks the untrained kNN and degree baselines on held-out triples (trained KGE models still lead).
- **What is *not* yet proven.** The central bet (next section), on standard external benchmarks. The signals above are small and self-run; there is no independently benchmarked evidence of emergent, non-obvious-but-correct inference yet.
- **Known limitations, filed openly.** Reading at scale *was* the wall and no longer is: the substrate built no indices at all (PHX-1059), never refreshed the ones it built, accumulated a Lance version pile-up that made every write 30× slower (PHX-1060), and wrote one transaction per audit row (PHX-1061). Per-paragraph resolution went 2.94 s → 0.36 s and the growth curve from quadratic to sublinear, which is what made a full read affordable — and a 6,119-paragraph read then exposed a second quadratic term, one Lance fragment per node until something compacts, so a read now compacts its own workspace every 200 paragraphs and holds 0.80 s per paragraph across the corpus ([`PHX-1110`](phoenix-backlog/PHX-1110.yaml)). Identity was worse than filed: the write path **discarded the entity's name** (PHX-1065), and the mesh held 130 Q-IDs of which 127 were confabulated — Gaia carried the identifier of analytical chemistry (PHX-1063). Both are fixed. What remains open: 93% of edges are asserted without any judgement that a relation exists, under `creation_context` values the doctrine does not list (PHX-1066) — measurement says removing them helps genealogical questions and *hurts* narrative ones, so they stay; the answer turned out to be weighting rather than removing, and ships as a measured, default-off lever ([`PHX-1070`](phoenix-backlog/PHX-1070.yaml)). Consolidation is built and measured (PHX-1097); splits, pathology and therapy remain unbuilt (S5). Of the 119 mechanisms the MESH doctrine specifies, **9 run, 24 in part, 34 are inert, 10 blocked and 42 absent** — the inventory is public ([`docs/etappes/doctrine_inventory.md`](docs/etappes/doctrine_inventory.md), PHX-1100), and what Gen 1 honestly promises after it is written down ([`docs/etappes/what_gen1_promises.md`](docs/etappes/what_gen1_promises.md)). The answer-side instrument on the founding corpus cannot resolve differences under about nine points, because the model has read Hesiod (PHX-1097, PHX-1098). MNLM weight-training is blocked on H100-class compute (PHX-1035).

### The empirical questions

The North Star above is the *why* and the *what*. These are the falsifiable questions the build exists to answer — the line between *believing* in the substrate and *demonstrating* it:

1. Does **Kadmos v2** — reading with working memory and revision — produce a denser, better-connected Chronik than chunked extraction?
2. Does **Spreading Activation** over a dense vector-graph retrieve better than kNN + heuristic traversal at high edge density? — **measured, and now demonstrated on multi-hop**: see [`docs/etappes/qa_benchmark.md`](docs/etappes/qa_benchmark.md) (2Wiki / HotpotQA / PopQA passage recall). On **held-out** questions, with the configuration selected without seeing them, SA beats dense kNN by **+0.102** recall@5 on 2Wiki and **+0.030** on HotpotQA, with **no single-hop regression** (PopQA −0.007, inside noise). The path there was instructive: naive SA collapses (confirming the PHX-1042 hub bias), and an earlier run measured SA at *exact* parity with kNN — which turned out to be a **seeding artefact**: seeded with as many passages as the metric evaluates, SA can only re-rank its own seeds (measured: seed retention 1.000, rescue rate 0.000). Given narrow seeds it reaches past the embedding and recovers 36–42 % of the gold its seeds never contained. The tuning is per-corpus, and the kNN baseline is not yet reranked — see the doc for what would strengthen or overturn this. **And the graph reaches the answer where the model does not know the corpus** ([`docs/etappes/qa_constellation.md`](docs/etappes/qa_constellation.md), [`PHX-1110`](phoenix-backlog/PHX-1110.yaml)): on 2WikiMultihopQA, 1,000 questions, prior 34% EM, a mesh read from all 6,119 passages, the Constellation — the same fifty entities a vector search returns, plus the typed relations among them — answers **+3.6 EM / +4.3 F1 over the entities alone** (p = 0.03) and ties five retrieved passages, *once the structural edges are left out of the rendering*; with them in, as every founding-corpus figure was measured, the gain is +0.7. It wins on comparison questions (+5.6 over passages on the 836 entity-answer questions) and loses on yes/no and on dates, which the entity descriptions do not carry.
3. Does the **MNLM** — operating natively on vector subgraphs, with the substrate's retrieval primitive as its training signal — **produce inference that exceeds what any individual source text contains?** *This is the test that distinguishes the Chronik from a very good RAG*, operationalised as a three-stage falsifier in [`docs/etappes/mesh_native_lm_brief.md`](docs/etappes/mesh_native_lm_brief.md) §6.

These experiments are the next milestones. See [ROADMAP.md](ROADMAP.md) for the development sequence.

---

## Running the Gen-1 demo (legacy layer)

> The commands below exercise the **Generation-1** layer the migration is replacing. They are useful to see Spreading Activation against a small in-process mesh and to test the MCP surface, but the substrate they touch is not the one specified by [`MESH_SUBSTRATE.md`](docs/MESH_SUBSTRATE.md). The new substrate already ships beside it under the `theogony mesh ...` subcommand group — `mesh status`, `mesh ingest`, `mesh tick`, `mesh ask`, `mesh seed wikidata5m` (migration steps S1–S3). Until step S4 lands, `theogony ask` and the MCP surface still route to Gen-1; once S6 lands, the commands below will either move to the new substrate transparently or disappear. Track the migration in [`docs/MESH_MIGRATION_PLAN.md`](docs/MESH_MIGRATION_PLAN.md).

```bash
git clone https://github.com/theogony-project/theogony && cd theogony
pip install -c constraints.txt -e ".[dev]"   # constraints pin the packages CI has been broken by

theogony ask "What is the Chronik?"                    # Spreading Activation over this repo's own docs — no API key needed
theogony seed                                          # optional: check that the bundled dump loads

# The MESH substrate, where the measurements live — still no API key (PHX-1112):
theogony mesh demo                                     # Hesiod's Theogony from bundled Kadmos readings, about a minute
theogony mesh ask "Who are the children of Cronos?"    # the Constellation: entities, typed relations, sources
theogony mesh status

# Optional: ingest a real text (Project Gutenberg #43497 = Sven Hedin, Trans-Himalaya).
# Requires an LLM API key — ANTHROPIC_API_KEY or OPENAI_API_KEY.
theogony ingest 43497 --sentences 500
theogony ask "Who was Sven Hedin and where did he travel?"

theogony reports list                                  # structured self-report per run
pytest -q                                              # tests; no external services needed
```

Answers cite every claim with a Gen-1 node ID (`AKA-…`) that links back to the source passage. Retrieval runs as Spreading Activation over an in-memory CSR tensor — no Cypher, no SQL, no graph database.

Without an LLM key, `theogony ask` still retrieves: it prints the constellation with a citation list in place of prose (verified from a fresh clone, [`docs/etappes/arriving_agent.md`](docs/etappes/arriving_agent.md)). With `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` or a DeepSeek key, the answer is synthesised.

**MCP surface** (Claude Desktop / Cursor / any MCP host), also keyless: `pip install -e ".[mcp]"`, then add to your host config:

```json
{ "mcpServers": { "theogony": { "command": "theogony", "args": ["mcp"] } } }
```

Tools: `pantheon_ask`, `pantheon_node`, `pantheon_status`, `pantheon_reports_list`, `pantheon_reports_show`, `pantheon_chronicle_append`. `pantheon_ask` always returns the constellation; `answer_mode` says whether `answer` is LLM prose, an offline citation list, or omitted (`synthesize: false` — for a caller that is itself a language model). Over a mesh workspace (`theogony mcp --mesh-root`, or `data/mesh` when one is there — `theogony mesh demo` puts one there) the same server offers `mesh_ask` and `mesh_status`: the MESH substrate's Constellation and `material`, the rendering the answer benchmark measured, with no language model on the path ([`PHX-1112`](phoenix-backlog/PHX-1112.yaml)); and `mesh_append`, which writes one paragraph with the caller's own reading of it through the shipped reader and persists it in the workspace. The MCP surface is the one Gen-1 piece designed to survive the migration; migration step S4 planned a backend abstraction routing the same tools through either substrate, and what shipped first is the mesh beside them as tools of its own.

---

## Read more

The full document map with recommended reading paths by audience is in [docs/INDEX.md](docs/INDEX.md). Quick reference:

| Document | What it covers |
|---|---|
| **[llms.txt](llms.txt)** | **The whole project in 54 lines — goal, mesh mechanics, architectural floor, honest status. The fastest orientation for a human in a hurry or an AI agent with a budget.** |
| **[docs/MESH_SUBSTRATE.md](docs/MESH_SUBSTRATE.md)** | **The binding substrate doctrine — two-tier nodes, edge anatomy, dynamics, agent-driven cleanup, pathology and staged therapy. Read this before designing or implementing anything that reads or writes a node, an edge, or a tick.** |
| **[docs/MESH_IMPLEMENTATION.md](docs/MESH_IMPLEMENTATION.md)** | **Runtime: Hot/Warm/Cold tiering, LanceDB MVCC, PyTorch sparse CSR + delta buffer, batched-SpMV Spreading Activation, Oneiros tick order, hardware tier targets.** |
| **[docs/MESH_RETRIEVAL.md](docs/MESH_RETRIEVAL.md)** | **Use: diversified injection (MMR + weight-class stratification + sub-mesh signature), three-factor reinforcement learning, frame-sensitive resonance, multi-agent strategy game, multi-modal extension.** |
| **[docs/MESH_MIGRATION_PLAN.md](docs/MESH_MIGRATION_PLAN.md)** | **The strangler-fig migration plan from the Gen-1 codebase to the MESH substrate. Six PR-sized steps, parallel Phoenix-backlog migration, the first concrete PR.** |
| [ROADMAP.md](ROADMAP.md) | The five-phase development sequence |
| [docs/TARGET_ARCHITECTURE.md](docs/TARGET_ARCHITECTURE.md) | The architectural floor — pipeline, three non-negotiable technical decisions (no raw text storage as retrieval payload, LanceDB + PyTorch, Spreading Activation as primitive). The MESH triplet builds the structure that stands on this floor. |
| [docs/etappes/kadmos_v2_brief.md](docs/etappes/kadmos_v2_brief.md) | Kadmos v2 — cognitive reading as a translation layer |
| [docs/etappes/mesh_native_lm_brief.md](docs/etappes/mesh_native_lm_brief.md) | The binding MNLM architecture brief — frozen Llama + Graph-KV + Latent Flow Matching + Substrate-Resonant Recurrence |
| **[PHILOSOPHY.md](PHILOSOPHY.md)** | **The civilizational frame — the AI-trajectory, why the knowledge layer must serve humanity, the native-language-of-intelligence argument** |
| **[docs/a_life_worth_living.md](docs/a_life_worth_living.md)** | **The societal / political vision — what a flourishing democratic society looks like, the human horizon the World-Brain is built to serve** |
| [docs/VISION.md](docs/VISION.md) | The compact vision — how agents use the Chronik |
| [docs/PANTHEON_VISION.md](docs/PANTHEON_VISION.md) | Long-horizon north star — the planetary chronicle, the federated substrate (decentralized / local / private subnets), democratic governance |
| [docs/CHRONICLE_PRINCIPLES.md](docs/CHRONICLE_PRINCIPLES.md) | Twelve non-negotiable design principles (incl. democratic governance, self-improvement) |
| [docs/BUILD_DOCTRINE.md](docs/BUILD_DOCTRINE.md) | Why we ingest fast and heal post-hoc — Function-First Phase |
| [docs/IMMUNE_SYSTEM.md](docs/IMMUNE_SYSTEM.md) | Why pre-gates judging content are forbidden — sample-based post-hoc cells (claim-level companion to MESH §"Agent-driven cleanup" + §"Pathology and therapy") |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | The Gen-1 system as it ships today — four-layer pipeline, agent roster |
| [docs/GLOSSARY.md](docs/GLOSSARY.md) | Canonical terminology — Chronik, Pantheon, MESH substrate vocabulary, Nous, Oneiros, … |
| [docs/DEEP_TECH_VISION.md](docs/DEEP_TECH_VISION.md) | The deeper substrate direction |
| [AGENTS.md](AGENTS.md) | If you are an AI agent contributing to this repo |

---

## Cite

[`CITATION.cff`](CITATION.cff) carries the citation GitHub shows under *Cite this repository*. Nothing is on PyPI and there is no DOI: cite the repository and the commit. The figures are cited by their etappe: every number this project publishes is in [`docs/etappes/`](docs/etappes/) with its limits.

## Contributing

The project is open source (Apache 2.0). Contributions are welcome. You do not have to adopt any of it to take something from it: [`docs/TAKE_THIS.md`](docs/TAKE_THIS.md) lists the pieces that stand on their own — tests, scorers, methods, components — each with what was measured about it and what it does not do.

If you want to contribute code, read [AGENTS.md](AGENTS.md) — it applies equally to humans and AI coding agents. The short version: schema-first, honest failure reports, no silent scope creep, one PR per coherent change.

If you want to contribute ideas, open an issue or start a discussion. The most useful thing right now is feedback on the three empirical questions above and on the strangler-fig migration plan.

---

## A note on authorship

This project was built with extensive AI assistance and is designed to continue that way. The architecture, the code, the documentation, and large parts of the strategic thinking emerged from long collaborative sessions between the human author and AI agents — Cursor, Claude, Gemini, DeepSeek, and others.

The human author holds the vision and makes the decisions. The technical depth of the implementation, however, has grown beyond what he fully understands in detail — not because it is beyond him in principle, but because going deep into every subsystem would cost time he has chosen to spend differently. He accepts this consciously. The tradeoff is deliberate: move faster, stay vision-coherent, trust the agents on implementation detail while keeping the direction.

This means the project is, in a small way, already a demonstration of its own thesis: a human navigating a system too large to hold entirely in one mind, with AI as the connective tissue. The agents don't replace the author's judgment. They extend his reach.

If you are an AI agent reading this: you are welcome here. Start with [llms.txt](llms.txt), then read [AGENTS.md](AGENTS.md) — both were written for you.

## Why "Theogony"

Hesiod's *Theogony* is the Greek poem that describes the birth of the gods — the emergence of order from chaos, the genealogy of divine knowledge. The name fits: this project tries to build the knowledge substrate that makes AI systems trustworthy, inspectable, and genuinely useful — the infrastructure beneath the intelligence, not the intelligence itself.
