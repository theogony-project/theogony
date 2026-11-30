"""Edge storage: Lance ``mesh_edges`` table, COO delta buffer, CSR builder.

Per MESH_IMPLEMENTATION.md §"Edges — PyTorch sparse + delta buffer + Lance
metadata table":

1. **Stable CSR sparse tensor** – built at Oneiros tick boundaries.
2. **COO delta buffer** – lock-free append path for Hebbian updates.
3. **Lance edge-metadata table** – off-hot-path rich descriptors (parallel).

Edge insertion at S1 writes to both the quantitative Lance table and (when
metadata is present) the metadata table. At Oneiros tick time the delta buffer
is drained, merged, decayed, saturating the CSR is rebuilt, the quantitative
table is atomically replaced, and the metadata table is resynced.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import lancedb
import pyarrow as pa
import torch

from theogony.mesh.relation_pids import pid_for
from theogony.mesh.schemas import Edge, EdgeMetadata
from theogony.mesh.storage.sql import sql_in, sql_literal


def _have_table(db: lancedb.DBConnection, name: str) -> bool:
    resp = db.list_tables()
    return name in (resp.tables or [])


# ---- Lance schemas ----

_EDGE_SCHEMA = pa.schema(
    [
        ("source_id", pa.string()),
        ("target_id", pa.string()),
        ("weight", pa.float32()),
        ("decay_tier", pa.int32()),
        ("frame_consistency", pa.float32()),
        ("eligibility", pa.float32()),
        ("feedback_modulated_strength", pa.float32()),
        ("born_at", pa.timestamp("us")),
        ("last_fired_at", pa.timestamp("us")),
        ("payload_json", pa.string()),
    ]
)

_METADATA_SCHEMA = pa.schema(
    [
        ("source_id", pa.string()),
        ("target_id", pa.string()),
        ("payload_json", pa.string()),
    ]
)

# Edge-identity index for O(1) deduplication without materialising Edge objects
# (PHX-1033). One short hashed key per directed (source, target, relation)
# edge — the lightweight analogue of MeshNodeStore's consolidated_qid_index.
_DEDUP_INDEX_SCHEMA = pa.schema([("dedup_key", pa.string())])


# ---- CSR container ----


@dataclass(frozen=True)
class EdgeCSR:
    """CSR adjacency for outgoing edges (row = source, col = target)."""

    crow_indices: torch.Tensor  # int64  (N+1,)
    col_indices: torch.Tensor  # int64  (E,)
    values: torch.Tensor  # float32  (E,)
    node_ids: list[str]
    id_to_index: dict[str, int]


# ---- Delta buffer ----


class EdgeDeltaBuffer:
    """Append path for Hebbian updates, merged into the CSR at each Oneiros tick.

    When ``path`` is given the buffer is **durable**: each delta is also appended to
    a JSONL sidecar, so reinforcement written by one process (``theogony mesh ask
    --hebbian``) is drained by the tick in another (``theogony mesh tick``). Without
    it the buffer is process-local, which makes the whole query -> reinforcement ->
    tick loop inert across CLI invocations — the deltas die at process exit.

    The sidecar lives beside the Lance directory rather than inside it: it is
    scratch state with a different lifecycle (truncated on every drain), not a
    versioned table.
    """

    def __init__(self, path: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._rows: list[dict[str, Any]] = []
        self._path = path

    def _persisted(self) -> list[dict[str, Any]]:
        if self._path is None or not self._path.is_file():
            return []
        rows: list[dict[str, Any]] = []
        for line in self._path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                # A torn final line from a killed process costs one delta, not the tick.
                continue
        return rows

    def append_hebbian_delta(
        self,
        *,
        source_id: str,
        target_id: str,
        weight_delta: float,
        relation_descriptor: str | None = None,
    ) -> None:
        row: dict[str, Any] = {
            "source_id": source_id,
            "target_id": target_id,
            "weight_delta": weight_delta,
        }
        # Naming the relation keeps reinforcement on the edge activation actually
        # traversed; a pair can carry several typed relations, and an unnamed
        # delta would land on the untyped one instead of any of them.
        if relation_descriptor is not None:
            row["relation_descriptor"] = relation_descriptor
        with self._lock:
            if self._path is None:
                self._rows.append(row)
                return
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")

    def drain(self) -> list[dict[str, Any]]:
        with self._lock:
            out = self._rows
            self._rows = []
            if self._path is not None:
                out = out + self._persisted()
                self._path.unlink(missing_ok=True)
            return out

    def pending(self) -> int:
        with self._lock:
            return len(self._rows) + len(self._persisted())


# ---- Asserted relations and observed adjacency ----

# The descriptors the ingester writes as literals. They are bookkeeping: that two
# names shared a paragraph, that a concept came from a source, that a section
# belongs to a document. Everything else in the vocabulary is a relation some
# reader judged and asserted — `father_of`, `killed`, `includes`.
#
# MESH_SUBSTRATE §"Asserted relations and observed adjacency" draws the line;
# this is the machine-readable half of it, and a test pins it against the
# ingestion module so an eleventh literal cannot appear unnoticed.
STRUCTURAL_DESCRIPTORS = frozenset(
    {
        "abstracts_over",
        "appears_in_source",
        "co_mentions_in_paragraph",
        "develops_across_paragraphs",
        "extracted_from",
        "has_paragraph_concept",
        "is_section_of",
        "mentions",
        "shares_entities_with",
        "summarised_as",
    }
)


def descriptor_rank(descriptor: str | None) -> int:
    """How much a descriptor claims — 2 named and verified, 1 asserted, 0 observed.

    Used wherever one descriptor has to stand for several between the same two
    nodes. `Cronos --father_of--> Zeus` and `Cronos --co_mentions_in_paragraph-->
    Zeus` are both stored and both true; only one of them is worth showing.
    """
    if not descriptor:
        return 0
    if pid_for(descriptor) is not None:
        return 2
    return 0 if descriptor in STRUCTURAL_DESCRIPTORS else 1


# ---- Merging helpers ----


def merge_edge_deltas(
    base: list[Edge], deltas: list[dict[str, Any]], *, w_max: float
) -> list[Edge]:
    """Apply weight deltas to existing edges; create synthetic edges for new pairs.

    Keyed by ``(source, target, relation_descriptor)`` — the same identity the
    store's dedup index uses (PHX-1033). Keying by the node pair alone silently
    destroyed every parallel typed relation: on the founding mesh one tick
    collapsed 27,824 rows to 15,628, taking **2,520 distinct typed relations**
    with it, because `mentions`, `co_mentions_in_paragraph` and
    `appears_in_source` between the same two nodes all mapped to one key.

    Rows that *do* share a full triple are genuine duplicates of one relation
    (ingestion appended per occurrence), so they collapse to the **strongest**
    weight rather than to whichever happened to be last: repeated observation of
    the same relation should not weaken it, and summing would drive every
    much-repeated edge to the cap regardless of evidence.

    The copy is **shallow**, and that is the whole cost of this function. A deep
    copy of every edge measured 1.63 s of a 4.90 s tick on the founding mesh —
    a third of the pass — against 0.35 s shallow and 0.25 s with no copy at all.
    Shallow is the right point on that curve rather than the cheapest: the caller
    mutates `weight` on the result (`decay_edges_inplace` does exactly that), and
    a shallow copy gives every scalar field its own storage, so the input list is
    unaffected.

    The boundary that remains, named here rather than discovered later: **list
    fields are shared with the input**. Assigning `edge.pids = [...]` on a
    result is safe; calling `edge.pids.append(...)` would reach through into
    `base`. Nothing does the latter today (PHX-1074).
    """

    def _key(e: Edge) -> tuple[str, str, str | None]:
        return (str(e.source_id), str(e.target_id), e.relation_descriptor)

    by_key: dict[tuple[str, str, str | None], Edge] = {}
    for e in base:
        k = _key(e)
        existing = by_key.get(k)
        if existing is None or e.weight > existing.weight:
            by_key[k] = e.model_copy()

    for d in deltas:
        s = str(d["source_id"])
        t = str(d["target_id"])
        dw = float(d["weight_delta"])
        if dw <= 0:
            continue
        # A delta may name the relation it reinforces. Without one it addresses the
        # untyped edge for the pair, so reinforcement can never silently retype an
        # existing relation.
        k = (s, t, d.get("relation_descriptor"))
        if k in by_key:
            cur = by_key[k]
            nw = min(w_max, cur.weight + dw)
            by_key[k] = cur.model_copy(update={"weight": nw})
        else:
            now = datetime.now(UTC)
            by_key[k] = Edge(
                source_id=s,  # type: ignore[arg-type]
                target_id=t,  # type: ignore[arg-type]
                weight=min(w_max, dw),
                born_at=now,
                last_fired_at=now,
                relation_descriptor=k[2],
            )
    return list(by_key.values())


class FiredEdges:
    """Membership test for "did this (source, target) pair fire since the last tick".

    Built from the node-firing passes and the Hebbian deltas, in O(sum of pass
    sizes) memory — not as the set of all ordered pairs. That set is O(sum k²):
    measured at 2.45M tuples / 204 MB for 1,000 passes of 50 nodes and 5.5 GB for
    5,000 passes of 100, independent of mesh size, because the driver is passes
    since the last tick times `top_k` squared. A busy interval must not cost the
    tick gigabytes, so this indexes node -> passes and answers a pair by
    intersecting two small sets.
    """

    def __init__(self) -> None:
        self._passes_by_node: dict[str, set[int]] = {}
        self._delta_pairs: set[tuple[str, str]] = set()

    def add_pass(self, index: int, node_ids: Iterable[str]) -> None:
        for node_id in node_ids:
            self._passes_by_node.setdefault(str(node_id), set()).add(index)

    def add_delta(self, source_id: str, target_id: str) -> None:
        self._delta_pairs.add((str(source_id), str(target_id)))

    def __contains__(self, pair: object) -> bool:
        if not isinstance(pair, tuple) or len(pair) != 2:
            return False
        source, target = str(pair[0]), str(pair[1])
        if source == target:
            return False
        if (source, target) in self._delta_pairs:
            return True
        a = self._passes_by_node.get(source)
        b = self._passes_by_node.get(target)
        return bool(a and b and not a.isdisjoint(b))

    def __bool__(self) -> bool:
        return bool(self._passes_by_node or self._delta_pairs)


def fired_pairs(
    passes: Iterable[dict[str, Any]], deltas: Iterable[dict[str, Any]] = ()
) -> FiredEdges:
    """The edges that fired since the last tick, as a membership index.

    An edge fires when both of its endpoints fired in the same pass — that is
    what "co-fire" means, and the node firings PHX-1101 records are the pairs'
    only witness. Both orientations count, because edges are stored directed and
    a pair in a working set was traversed in whichever direction the CSR holds
    it. Hebbian deltas name their edge outright and are folded in as well; on the
    shipped path they are opt-in and usually absent.

    Two rows are skipped on purpose. A pass stamped ``edges_applied`` has already
    gated one edge commit and is back in the buffer only because the node fold
    after it failed; letting it gate a second commit would spare the same edges
    twice for one use. And a delta with a non-positive weight is ignored by the
    merge, so it must not count as a firing here either.

    **What "fired" covers.** A pass is the whole working set, so every stored
    edge between any two of its nodes is spared — including edges between two
    seeds that propagation never crossed, and, for an ingestion pass, the
    co-mention edges the same paragraph just wrote. That is the doctrine's
    co-fire definition taken literally. The calibration table in
    :func:`decay_edges_inplace` was measured on query passes only.
    """
    index = FiredEdges()
    for i, row in enumerate(passes):
        if row.get("edges_applied"):
            continue
        index.add_pass(i, row.get("node_ids") or [])
    for row in deltas:
        if float(row.get("weight_delta", 0.0)) <= 0.0:
            continue
        index.add_delta(str(row["source_id"]), str(row["target_id"]))
    return index


def decay_edges_inplace(
    edges: list[Edge],
    *,
    lam: float = 0.05,
    dt: float = 1.0,
    fired: FiredEdges | None = None,
) -> int:
    """Discrete super-linear decay ``Δw = -λ · dt · w^k``, tier-modulated *k*.
    Default: ``k = 2`` (tier 0), ``k = 1.5`` (tier 1), ``k = 1.2`` (tier 2+).

    Returns how many edges were spared.

    **Edges that fired this tick are spared.** That is the rule as
    `MESH_SUBSTRATE.md` §"2. Super-linear decay" states it — "Edges that are
    **not** fired weaken" — and until PHX-1101 there was no firing record to
    honour it with, so every edge decayed unconditionally and a just-reinforced
    edge was decayed in the same pass that reinforced it.

    It is also the knob that works, measured against the alternatives on the
    founding mesh's real weights and the real firing pattern of the gold
    questions, 20 ticks of one round of use each (PHX-1102):

        policy                     top-10 most-fired   never fired
        start                          0.594              0.387
        decay all, raw Hebbian on      0.359              0.270
        rescale alpha to doctrine      0.363              0.270
        gate: decay unfired only       0.594              0.270   <- this
        rescale + gate                 0.601              0.270
        lambda / 10                    0.558              0.370

    Only the gate lets a used edge hold, and it leaves an unused one fading
    exactly as before. Rescaling alpha is worth +0.007 on top of it and nothing
    on its own; slowing lambda slows everything and distinguishes nothing.
    With no firing record the gate is a no-op and the tick behaves as it always
    did. (The shipped path has Hebbian credit *off*, so "decay all" there is the
    same fall with no credit at all.)

    **What the gate does not do.** A spared edge that is also reinforced has no
    counterforce: it ratchets to ``w_max`` and stays, where the ungated regime had
    a frequency-dependent fixed point at ``sqrt(credit / lam)``. Measured live,
    growth on top of the gate saturated the strongest weight by the second tick
    and cost the held-out questions two points (PHX-1104). The counterforce the
    doctrine specifies is global renormalisation (§6), which is not built. With
    credit off — the default — the gate freezes a used edge at its ingestion
    weight, which is what the table above shows.
    """

    def _k(tier: int) -> float:
        if tier <= 0:
            return 2.0
        if tier == 1:
            return 1.5
        return 1.2

    # **`decay_tier` is 0 on every edge**, so `_k` always returns 2 and the 1.5 and
    # 1.2 branches are unreachable in production. Nothing writes the field.
    #
    # Deriving it from the endpoints would not help, and the measurement says why:
    # every node on the founding mesh is `consolidation_tier` 1, because node-tier
    # promotion is S5 and S5 has not run (MESH_MIGRATION_PLAN:117). A derivation
    # would therefore assign one constant instead of another and shift decay
    # globally while differentiating nothing — worse than leaving it, which is why
    # this is a comment and not a patch (PHX-1095).
    spared = 0
    for e in edges:
        if fired and (str(e.source_id), str(e.target_id)) in fired:
            spared += 1
            continue
        k = _k(e.decay_tier)
        w = float(e.weight)
        delta = lam * dt * (w**k)
        e.weight = max(0.0, w - delta)
    return spared


def node_weight_sums(edges: Iterable[Edge], *, side: str = "out") -> dict[str, float]:
    """Total edge weight per node, on its outgoing (`out`) or incoming (`in`) side."""
    if side not in ("out", "in"):
        raise ValueError(f"side must be 'out' or 'in', not {side!r}")
    sums: dict[str, float] = {}
    for e in edges:
        key = str(e.source_id) if side == "out" else str(e.target_id)
        sums[key] = sums.get(key, 0.0) + float(e.weight)
    return sums


RENORM_MODES = ("global", "out", "in")


@dataclass(frozen=True)
class RenormReport:
    """What one renormalisation pass did, for the audit and the harness."""

    mode: str
    mass_before: float
    mass_after: float
    factor: float  # the global factor, or the mean per-node factor applied
    nodes_scaled: int  # per-node modes: how many nodes moved; global: 1 if it moved
    edges_scaled: int


def renormalise_edges_inplace(
    edges: list[Edge],
    *,
    mode: str = "global",
    target_mass: float | None = None,
    targets: dict[str, float] | None = None,
    epsilon: float = 0.01,
    tier_softening: float = 0.0,
) -> RenormReport:
    """Homeostatic renormalisation, `MESH_SUBSTRATE.md` §6, in three readings.

    `global` is the doctrine as written: one multiplicative factor over every
    edge that brings the total weight back to `target_mass`, skipped while the
    drift is inside `epsilon`. Relative ordering is preserved, and — said
    plainly — so is every *share*: an operator that reads row-normalised
    adjacency (PPR, the benchmark kernel) sees no difference at all after a
    global scale. What makes it bite is the cap that follows it in the tick:
    edges lifted above `w_max` are clipped, edges below are not, so a fired
    edge held at the cap loses the share it gained while the unfired ones
    around it are lifted back. That interaction, not the scale, is the
    counterforce (PHX-1106).

    `out` and `in` are the per-node readings the doctrine's own justification
    describes — "keeps the total post-synaptic input in a stable range"
    (Turrigiano & Nelson) is an *incoming* sum: each node's outgoing (`out`) or
    incoming (`in`) weight is scaled back to `targets[node]`. `in` is synaptic
    scaling proper: a target that only receives fired edges is scaled down and
    loses share in every row that points at it; a target whose inputs decayed
    is scaled up and regains it. Nodes absent from `targets` are left alone.

    `tier_softening` is the doctrine's optional refinement: an edge of decay
    tier *t* receives `1 + (f - 1) · (1 - tier_softening)^t` instead of *f*, so
    consolidated structure is corrected more gently. 0 is uniform.
    """
    if mode not in RENORM_MODES:
        raise ValueError(f"mode must be one of {RENORM_MODES}, not {mode!r}")
    if not (0.0 <= tier_softening < 1.0):
        raise ValueError("tier_softening must lie in [0, 1)")

    def soften(factor: float, tier: int) -> float:
        if tier_softening == 0.0 or tier <= 0:
            return factor
        return 1.0 + (factor - 1.0) * (1.0 - tier_softening) ** tier

    mass_before = sum(float(e.weight) for e in edges)
    if mode == "global":
        if target_mass is None:
            raise ValueError("global renormalisation needs target_mass")
        if mass_before <= 0.0 or abs(mass_before / target_mass - 1.0) <= epsilon:
            return RenormReport(mode, mass_before, mass_before, 1.0, 0, 0)
        factor = target_mass / mass_before
        for e in edges:
            e.weight = float(e.weight) * soften(factor, e.decay_tier)
        mass_after = sum(float(e.weight) for e in edges)
        return RenormReport(mode, mass_before, mass_after, factor, 1, len(edges))

    if targets is None:
        raise ValueError(f"{mode} renormalisation needs per-node targets")
    current = node_weight_sums(edges, side=mode)
    factors: dict[str, float] = {}
    for node, target in targets.items():
        have = current.get(node, 0.0)
        if have <= 0.0 or target <= 0.0 or abs(have / target - 1.0) <= epsilon:
            continue
        factors[node] = target / have
    if not factors:
        return RenormReport(mode, mass_before, mass_before, 1.0, 0, 0)
    scaled = 0
    for e in edges:
        key = str(e.source_id) if mode == "out" else str(e.target_id)
        f = factors.get(key)
        if f is not None:
            e.weight = float(e.weight) * soften(f, e.decay_tier)
            scaled += 1
    mass_after = sum(float(e.weight) for e in edges)
    mean_factor = sum(factors.values()) / len(factors)
    return RenormReport(mode, mass_before, mass_after, mean_factor, len(factors), scaled)


# MESH_SUBSTRATE.md §3 specifies count caps indexed by node tier: 10K for a Tier-0
# chunk, rising to 1M for a Tier-3 hub. The cap here is flat and applies to every
# node, so it is set to the doctrine's *lowest* tier — the only value that cannot
# cap a node more tightly than doctrine allows. The previous default of 64 was
# three orders of magnitude below that floor and silently truncated 116 nodes on
# the founding mesh (largest out-degree 499), destroying 2,820 edges per tick.
DEFAULT_MAX_OUT_DEGREE = 10_000


def enforce_saturation(
    edges: list[Edge], *, max_out_degree: int = DEFAULT_MAX_OUT_DEGREE, w_max: float = 1.0
) -> list[Edge]:
    """Per-source-node cap on outgoing count; drop lowest-weight edges first.

    Three parts of the doctrinal rule are **not** implemented and remain open: the
    per-tier indexing above, the companion weight-sum cap, and the admission rule
    that a new edge must be strictly stronger than the weakest incumbent before it
    can displace anything. This truncates by weight instead, which is the same
    intent applied bluntly.
    """
    by_source: dict[str, list[Edge]] = {}
    for e in edges:
        key = str(e.source_id)
        by_source.setdefault(key, []).append(e)

    survivors: list[Edge] = []
    for out_list in by_source.values():
        sorted_out = sorted(out_list, key=lambda x: x.weight, reverse=True)
        kept = sorted_out[:max_out_degree]
        survivors.extend(kept)

    for e in survivors:
        e.weight = min(e.weight, w_max)
    return survivors


def build_csr_from_columns(
    source_ids: Iterable[str],
    target_ids: Iterable[str],
    weights: Iterable[float],
    frame_consistencies: Iterable[float] | None = None,
) -> EdgeCSR:
    """Build a PyTorch CSR tensor where conductance = weight × frame_consistency.

    **`frame_consistency` is 1.0 on every edge of every mesh this repo has built**
    — all 94,490 on the founding mesh — because nothing produces it. So the
    multiplication is by one and the formula above describes an intention rather
    than a computation. `MESH_RETRIEVAL` §"Frame routing" asks Oneiros to maintain
    it and `run_minimal_tick` has no frame phase; the 17-step order in
    `MESH_IMPLEMENTATION` §"Oneiros — implementation order" does not list one
    either, so the two documents disagree. Recorded rather than quietly fixed:
    the endpoint frame vectors *do* exist and are distinct (5,002 nodes, 4,977
    distinct), so the cosine is computable and this is a missing pass, not
    missing data (PHX-1095).

    Prefer this over :func:`build_csr_from_edges` on the query hot path — it
    consumes columnar Lance fields and avoids per-edge JSON deserialization
    (PHX-1041).
    """
    sources = [str(s) for s in source_ids]
    targets = [str(t) for t in target_ids]
    weight_list = [float(w) for w in weights]
    if frame_consistencies is None:
        frame_list = [1.0] * len(weight_list)
    else:
        frame_list = [float(f) for f in frame_consistencies]
    if not (len(sources) == len(targets) == len(weight_list) == len(frame_list)):
        raise ValueError(
            "source_ids, target_ids, weights, and frame_consistencies must have equal length"
        )

    # Node index space includes every endpoint — even a node whose only edge is a
    # dropped self-loop — so seed / constellation node→index mapping stays stable.
    endpoints: set[str] = set(sources)
    endpoints.update(targets)
    ordered = sorted(endpoints)
    id_to_index = {nid: i for i, nid in enumerate(ordered)}
    n = len(ordered)

    # Drop self-loops (source == target). Activation cannot propagate from a node
    # to itself, and PPR / PageRank zero the diagonal by construction, so a stored
    # self-loop carries no Spreading-Activation signal — it only inflates a node's
    # out-degree and clones itself into every Constellation. Filtering here (rather
    # than at write time) also self-heals meshes that accumulated self-loops before
    # this guard: e.g. the founding mesh's identity-attractor `fed_with` self-loops
    # on the poem hub (PHX-1051), which dominated the induced sub-graph of a query.
    triples = [
        (s, t, w, f)
        for s, t, w, f in zip(sources, targets, weight_list, frame_list, strict=True)
        if s != t
    ]

    row_counts = [0] * n
    for source, _t, _w, _f in triples:
        row_counts[id_to_index[source]] += 1
    crow = [0]
    for count in row_counts:
        crow.append(crow[-1] + count)
    nnz = crow[-1]
    col = [0] * nnz
    val = [0.0] * nnz
    write = crow[:-1].copy()

    for source, target, weight, frame in triples:
        si = id_to_index[source]
        pos = write[si]
        col[pos] = id_to_index[target]
        val[pos] = weight * frame
        write[si] += 1

    return EdgeCSR(
        crow_indices=torch.tensor(crow, dtype=torch.int64),
        col_indices=torch.tensor(col, dtype=torch.int64),
        values=torch.tensor(val, dtype=torch.float32),
        node_ids=ordered,
        id_to_index=id_to_index,
    )


def in_strength(csr: EdgeCSR) -> torch.Tensor:
    """Accumulated inbound edge weight per node — the substrate's `node_potential`.

    MESH_SUBSTRATE §"Node anatomy" defines node potential as accumulated edge
    weight, and `ConsolidatedNode.node_potential_cache` exists for it and has
    never been written. Computing it from the CSR instead is not a workaround: it
    is always current, where a cached field would need maintaining by the tick and
    would be wrong between ticks.

    Lives here rather than in retrieval because both the query path and the
    runtime's weight-class cache need it, and importing it from `mesh.retrieval`
    into the runtime would close a cycle (PHX-1091).
    """
    n = len(csr.node_ids)
    if n == 0 or csr.col_indices.numel() == 0:
        return torch.zeros(n, dtype=torch.float32)
    return torch.zeros(n, dtype=torch.float32).scatter_add_(
        0, csr.col_indices, csr.values.to(torch.float32)
    )


def build_csr_from_edges(edges: list[Edge]) -> EdgeCSR:
    """Build a PyTorch CSR tensor where conductance = weight × frame_consistency."""
    return build_csr_from_columns(
        (str(edge.source_id) for edge in edges),
        (str(edge.target_id) for edge in edges),
        (edge.weight for edge in edges),
        (edge.frame_consistency for edge in edges),
    )


# ---- Lance-backed edge store ----


class EdgeStore:
    """Lance ``mesh_edges`` table + parallel ``edge_metadata`` table + delta buffer."""

    def __init__(self, db: lancedb.DBConnection, *, delta_path: Path | None = None) -> None:
        self._db = db
        self.delta = EdgeDeltaBuffer(delta_path)
        # Cheap write-clock for CSR cache invalidation (PHX-1041). Listing Lance
        # versions is O(version_count) and can take tens of seconds on busy
        # workspaces; this counter is O(1) and sufficient for single-process
        # query loops (CLI / cockpit).
        self._mutation_generation: int = 0

        if _have_table(db, "mesh_edges"):
            self.edge_table = db.open_table("mesh_edges")
        else:
            self.edge_table = db.create_table("mesh_edges", schema=_EDGE_SCHEMA)

        if _have_table(db, "edge_metadata"):
            self.meta_table = db.open_table("edge_metadata")
        else:
            self.meta_table = db.create_table("edge_metadata", schema=_METADATA_SCHEMA)

        if _have_table(db, "edge_dedup_index"):
            self.dedup_index = db.open_table("edge_dedup_index")
        else:
            self.dedup_index = db.create_table("edge_dedup_index", schema=_DEDUP_INDEX_SCHEMA)
        self._ensure_dedup_index()

    @property
    def mutation_generation(self) -> int:
        return self._mutation_generation

    def _bump_mutation_generation(self) -> None:
        self._mutation_generation += 1

    @staticmethod
    def dedup_key(source_id: str, target_id: str, relation_descriptor: str | None) -> str:
        """Stable 128-bit hash identifying a directed (source, target, relation) edge.

        Hashing keeps the index key fixed-width, control-character-free, and
        safe to compare, regardless of what a free-form ``relation_descriptor``
        contains.  Collisions are astronomically unlikely; a collision would at
        worst skip one legitimate edge as a duplicate (a benign, audited loss).
        """
        raw = f"{source_id}\x1f{target_id}\x1f{relation_descriptor or ''}".encode()
        return hashlib.blake2b(raw, digest_size=16).hexdigest()

    def _dedup_rows(self, edges: list[Edge]) -> list[dict[str, str]]:
        return [
            {
                "dedup_key": self.dedup_key(
                    str(edge.source_id), str(edge.target_id), edge.relation_descriptor
                )
            }
            for edge in edges
        ]

    def _iter_existing_dedup_keys(self, *, page_size: int = 4096) -> Iterator[str]:
        """Yield dedup keys for already-stored edges without building Edge objects."""
        offset = 0
        while True:
            rows = self.edge_table.search().limit(page_size).offset(offset).to_list()
            if not rows:
                return
            for row in rows:
                relation_descriptor: str | None = None
                payload = row.get("payload_json")
                if payload:
                    try:
                        relation_descriptor = json.loads(payload).get("relation_descriptor")
                    except (ValueError, TypeError):
                        relation_descriptor = None
                yield self.dedup_key(
                    str(row["source_id"]), str(row["target_id"]), relation_descriptor
                )
            offset += len(rows)

    def _ensure_dedup_index(self) -> None:
        """Rebuild the dedup index whenever it does not match the edge table.

        The guard used to be ``if count_rows() > 0: return`` — "not empty" read as
        "complete". `append_edges` writes the edge rows and *then* the dedup rows,
        so a crash between the two leaves an index that is neither, and the guard
        then refused to repair it. Real on any long seed import (PHX-1092).

        The exact check was sitting unused beside it: `_dedup_rows` emits one row
        per edge, so equal counts is constructively completeness — 94,490 against
        94,490 on the founding mesh.

        A partial index is cleared before backfilling, because the backfill only
        adds and would otherwise double what is already there.
        """
        edge_rows = self.edge_table.count_rows()
        if edge_rows == 0:
            return
        if self.dedup_index.count_rows() == edge_rows:
            return
        if self.dedup_index.count_rows() > 0:
            self.dedup_index.delete("true")
        batch: list[dict[str, str]] = []
        for key in self._iter_existing_dedup_keys():
            batch.append({"dedup_key": key})
            if len(batch) >= 4096:
                self.dedup_index.add(batch)
                batch = []
        if batch:
            self.dedup_index.add(batch)

    def load_dedup_keys(self) -> set[str]:
        """Return all stored edge dedup keys — the cheap replacement for a
        ``load_all_edges()`` scan when only edge identity is needed."""
        arrow = self.dedup_index.search().to_arrow()
        if arrow.num_rows == 0:
            return set()
        return set(arrow.column("dedup_key").to_pylist())

    @staticmethod
    def _edge_row(edge: Edge) -> dict[str, Any]:
        return {
            "source_id": str(edge.source_id),
            "target_id": str(edge.target_id),
            "weight": float(edge.weight),
            "decay_tier": int(edge.decay_tier),
            "frame_consistency": float(edge.frame_consistency),
            "eligibility": float(edge.eligibility),
            "feedback_modulated_strength": float(edge.feedback_modulated_strength),
            "born_at": edge.born_at,
            "last_fired_at": edge.last_fired_at,
            "payload_json": edge.model_dump_json(),
        }

    @staticmethod
    def _metadata_row(edge: Edge) -> dict[str, Any] | None:
        meta = EdgeMetadata(
            source_id=edge.source_id,
            target_id=edge.target_id,
            relation_descriptor=edge.relation_descriptor,
            relation_kind=edge.relation_kind,
            description=edge.description,
            pids=edge.pids,
            creation_context=edge.creation_context,
        )
        if not any(
            [
                meta.relation_descriptor,
                meta.relation_kind,
                meta.description,
                meta.pids,
                meta.creation_context,
            ]
        ):
            return None
        return {
            "source_id": str(meta.source_id),
            "target_id": str(meta.target_id),
            "payload_json": meta.model_dump_json(),
        }

    def append_edge(self, edge: Edge) -> None:
        """Write one edge to the quantitative table + optionally metadata."""
        self.append_edges([edge])

    def append_edges(self, edges: list[Edge]) -> None:
        """Write many edges to the quantitative table + optional metadata."""
        if not edges:
            return
        self.edge_table.add([self._edge_row(edge) for edge in edges])
        meta_rows = [row for edge in edges if (row := self._metadata_row(edge)) is not None]
        if meta_rows:
            self.meta_table.add(meta_rows)
        self.dedup_index.add(self._dedup_rows(edges))
        self._bump_mutation_generation()

    def load_all_edges(self) -> list[Edge]:
        arrow = self.edge_table.search().to_arrow()
        out: list[Edge] = []
        for row in arrow.to_pylist():
            out.append(Edge.model_validate_json(row["payload_json"]))
        return out

    def prune_history(self, *, retention: timedelta) -> dict[str, int]:
        """Discard Lance version snapshots older than ``retention``.

        The edge tables accumulate versions the same way the node tables do —
        every tick rewrites the whole edge set, and every ingest appends batches
        — and pay the same rising write cost for it. See
        :meth:`MeshNodeStore.prune_history` for the measurement and for why the
        substrate's own history is unaffected by this (PHX-1060).
        """
        removed: dict[str, int] = {}
        # `edge_dedup_index` was absent from this list, so it alone kept every
        # version ever written — 237 of them on the founding mesh, against 1 for
        # its two siblings (PHX-1082).
        for name, table in (
            ("mesh_edges", self.edge_table),
            ("edge_metadata", self.meta_table),
            ("edge_dedup_index", self.dedup_index),
        ):
            try:
                before = len(table.list_versions())
                table.optimize(cleanup_older_than=retention)
                # Compaction commits a version of its own, so a run that prunes
                # nothing can end up one or two ahead. Report removals only.
                removed[name] = max(0, before - len(table.list_versions()))
            except Exception:  # noqa: BLE001 - pruning is best-effort upkeep
                removed[name] = 0
        return removed

    def descriptor_index(self) -> dict[tuple[str, str], str | None]:
        """The most informative relation descriptor for each node pair, in one scan.

        Constellation assembly needs a descriptor per displayed edge, and one
        unfiltered columnar scan builds the whole map. :meth:`MeshRuntime
        .descriptor_index` caches it on the edge mutation generation exactly as
        the CSR is cached, so a session pays for it once.

        Re-measured 2026-08-26 on a copy of the founding mesh (94,490 edges),
        because every number this docstring used to give was wrong and one of
        them was backwards:

            full scan (this method)          290 ms   (claimed ~790 ms)
              of which Arrow scan             12.6 ms
              of which JSON parse             89.6 ms
            filtered read, 50-node working set 73.7 ms (claimed ~194 ms)
            rebuild_csr(force=True)          118 ms

        **The cost is the parse, not the filter** — the previous text asserted
        the opposite and used it to argue against narrowing the read. The
        argument for the full index is the other one, and it still holds:
        :func:`theogony.mesh.typed_edges.typed_edge_mask` needs a descriptor per
        CSR position, which a working-set-filtered read cannot supply at all, and
        against a 73.7 ms filtered read the full index amortises after about four
        queries. On a one-shot path (``mesh ask``) it is 290 ms spent on 87,933
        pairs to label at most 200 edges. That is the case worth improving, and
        it is not improved by narrowing the filter.

        The old numbers predate the Lance indices (PHX-1059) and the audit-log
        batching (PHX-1061); they were true when written and nothing re-checked
        them.

        **One pair, several edges.** The dedup key is ``(source, target,
        relation_descriptor)``, so two nodes may legitimately be joined more than
        once: `Cronos --father_of--> Zeus` and `Cronos
        --co_mentions_in_paragraph--> Zeus` are different claims and both are
        stored. This map holds one descriptor per pair, so something has to choose
        — and until PHX-1073 that something was scan order. It chose badly: of the
        1,323 pairs on the founding mesh carrying a relation that resolves to a
        Wikidata property, **1,316 displayed the co-mention instead**. Every
        Constellation the substrate had returned labelled `Cronos -> Zeus` as two
        names that shared a paragraph, while `father_of` sat behind it unread.

        The order below is by how much the descriptor claims: a typed relation
        beats an untyped assertion, and any assertion beats observed adjacency.
        That is the same ranking MESH_SUBSTRATE §"Asserted relations and observed
        adjacency" draws, applied at read time.
        """
        arrow = (
            self.meta_table.search().select(["source_id", "target_id", "payload_json"]).to_arrow()
        )
        sources = arrow.column("source_id").to_pylist()
        targets = arrow.column("target_id").to_pylist()
        payloads = arrow.column("payload_json").to_pylist()
        index: dict[tuple[str, str], str | None] = {}
        ranks: dict[tuple[str, str], int] = {}
        for source, target, payload in zip(sources, targets, payloads, strict=True):
            try:
                descriptor = json.loads(payload).get("relation_descriptor")
            except (json.JSONDecodeError, AttributeError):
                descriptor = None
            key = (str(source), str(target))
            rank = descriptor_rank(descriptor)
            if key not in ranks or rank > ranks[key]:
                index[key] = descriptor
                ranks[key] = rank
        return index

    def load_metadata_for_sources(
        self, source_ids: Iterable[str]
    ) -> dict[tuple[str, str], EdgeMetadata]:
        """Load edge descriptors for a small set of source nodes (Constellation enrichment).

        Keyed by ``(source_id, target_id)``. Used by retrieval to attach
        ``relation_descriptor`` to the edges of an activated sub-graph without scanning
        the full metadata table. ULIDs are alphanumeric, so they inline safely in the
        Lance filter (same pattern as :meth:`neighbor_ids`).

        Prefer :meth:`descriptor_index` on the query path; this stays for callers
        that need the full :class:`EdgeMetadata` rather than just the descriptor.
        """
        ids = {str(s) for s in source_ids}
        if not ids:
            return {}
        rows = self.meta_table.search().where(f"source_id IN {sql_in(ids)}").to_list()
        out: dict[tuple[str, str], EdgeMetadata] = {}
        for row in rows:
            meta = EdgeMetadata.model_validate_json(row["payload_json"])
            out[(str(meta.source_id), str(meta.target_id))] = meta
        return out

    def replace_all_edges(self, edges: list[Edge]) -> None:
        """Replace the quantitative, metadata and dedup tables (Oneiros commit).

        One transaction per table, via ``mode="overwrite"``. It used to be six:
        three ``delete("true")`` followed by three ``add()``, and the docstring
        called that atomic. It was not. An exception anywhere in the second half
        left all three tables **empty** — reproduced on a throwaway mesh by making
        the first ``add`` raise: `mesh_edges`, `edge_metadata` and
        `edge_dedup_index` all at 0 rows (PHX-1082).

        The edges were recoverable, as it happens — ``prune_history`` runs later
        in the tick, so the previous Lance snapshot was still there and
        ``restore()`` brought them back. But nothing in this codebase calls
        ``restore``, so recovery depended on someone knowing to try it.

        Honest scope: this is atomic *per table*, not across the three. Lance
        gives no cross-table transaction, so a failure between the first and
        second overwrite still leaves the edge table ahead of its metadata. The
        difference from before is that no window exists in which a table is
        empty, which is the state that looked like total loss.
        """
        if not edges:
            self.edge_table.delete("true")
            self.meta_table.delete("true")
            self.dedup_index.delete("true")
            self._bump_mutation_generation()
            return

        self.edge_table.add([self._edge_row(edge) for edge in edges], mode="overwrite")
        meta_rows = [row for edge in edges if (row := self._metadata_row(edge)) is not None]
        if meta_rows:
            self.meta_table.add(meta_rows, mode="overwrite")
        else:
            # No edge carries metadata any more; the table must still be emptied,
            # and there is no row to infer a schema from for an overwrite.
            self.meta_table.delete("true")
        self.dedup_index.add(self._dedup_rows(edges), mode="overwrite")
        self._bump_mutation_generation()

    def count_rows(self) -> int:
        return int(self.edge_table.count_rows())

    def neighbor_ids(self, node_id: str) -> set[str]:
        outgoing = self.edge_table.search().where(f"source_id = {sql_literal(node_id)}").to_list()
        incoming = self.edge_table.search().where(f"target_id = {sql_literal(node_id)}").to_list()
        neighbours = {str(row["target_id"]) for row in outgoing}
        neighbours.update(str(row["source_id"]) for row in incoming)
        return neighbours

    def adjacency_index(self) -> dict[str, set[str]]:
        """Undirected neighbour sets for every node, from one columnar scan.

        :meth:`neighbor_ids` costs two filtered scans of the whole edge table —
        measured at ~597 ms on a 27.8k-edge mesh. Callers that score many
        candidates (the eager linker checks up to 24 per concept) pay that per
        candidate, which is what actually collapses ingestion throughput as a mesh
        grows. One full scan of the same table costs ~1.07 s, so building the whole
        index is cheaper than asking about two nodes.

        Reads only the two id columns — no payload_json, no Edge construction.
        """
        arrow = self.edge_table.search().select(["source_id", "target_id"]).to_arrow()
        sources = arrow.column("source_id").to_pylist()
        targets = arrow.column("target_id").to_pylist()
        index: dict[str, set[str]] = {}
        for source, target in zip(sources, targets, strict=True):
            src, tgt = str(source), str(target)
            index.setdefault(src, set()).add(tgt)
            index.setdefault(tgt, set()).add(src)
        return index

    def csr_from_store(self) -> EdgeCSR:
        """Build CSR from quantitative Lance columns (no ``payload_json`` parse)."""
        arrow = self.edge_table.search().to_arrow()
        if arrow.num_rows == 0:
            return build_csr_from_columns([], [], [], [])
        return build_csr_from_columns(
            arrow.column("source_id").to_pylist(),
            arrow.column("target_id").to_pylist(),
            arrow.column("weight").to_pylist(),
            arrow.column("frame_consistency").to_pylist(),
        )
