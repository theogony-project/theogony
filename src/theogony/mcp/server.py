"""
Theogony MCP server — Model Context Protocol surface (Gen 1, read-side).

Exposes the Chronik's most distinctive primitives as MCP tools so any
MCP-compatible host (Claude Desktop, Cursor, ChatGPT Desktop, Codex,
or any other MCP client) can ask, explore, and inspect Theogony
without a custom integration.

Tools (Gen 1, read-side surface)
--------------------------------

- ``pantheon_ask``           — cited answer with verdict + Constellation
- ``pantheon_node``          — Hover-Lupe: node + depth-1 neighborhood
- ``pantheon_status``        — current configuration + report counts
- ``pantheon_reports_list``  — recent run reports across types
- ``pantheon_reports_show``  — one report's full JSON
- ``pantheon_chronicle_append`` — bounded upsert of short text fragments as
  ``KnowledgeNode`` rows (``mcp_agent`` provenance, ``hypothesized``);
  persists when the store is Neo4j; with ``--seed`` the in-memory demo
  grows until the process restarts.

Tools (MESH substrate, read-side; PHX-1112)
-------------------------------------------

- ``mesh_ask``    — the Constellation ``retrieve()`` produces over a
  :class:`~theogony.mesh.runtime.oneiros_tick.MeshRuntime` workspace, plus
  the text rendering of it that the answer benchmarks measured. No language
  model anywhere on this path.
- ``mesh_status`` — node, edge and tick counts of the open workspace, its
  vector dimensions, and whether this server's embedder matches them.
- ``mesh_append`` — write one paragraph into the workspace with the reading
  the caller supplies (concepts, relations, stance in the reader's own
  schema), replayed through the shipped reader: the same linker, identity
  resolution, typed edges and frames a live read produces, with the agent
  as the language model. Persists in the workspace. No content gate — the
  schema is checked, the claims are not (IMMUNE_SYSTEM.md); provenance
  ``mcp_agent``.

The workspace is opened once per session (``theogony mcp --mesh-root``, or
``{data_dir}/mesh`` when a workspace is there) and never created: a server
that merely wants to know whether there is something to serve must not leave
an empty mesh behind. Until the workspace exists the two tools answer with
an error that says how to get one; the ``pantheon_*`` tools are unaffected.

Lifespan and ownership
----------------------

Mirrors :func:`theogony.api.app.lifespan` (Plan §4.4): one owner per
``settings`` / ``audit`` / ``wd_cache`` / ``embedder`` / ``llm`` /
``store`` / ``report_writer``. The OneirosWorker is intentionally not
started here — MCP sessions can be very short (seconds), and the
worker is most useful when the store outlives a single session
(``theogony serve`` remains the long-lived process).

Why not include ``pantheon_ingest_*`` yet
-----------------------------------------

A bounded ingest is 5–20 min wall-clock; most MCP hosts time out tool
calls in ~30 s. The right shape (background ingest with status polled
via reports) is a Gen-2 follow-up, not part of this first cut.
``pantheon_chronicle_append`` is the fast path: synchronous upserts of
small embedded fragments under :class:`~theogony.config.settings.McpAppendSettings`
caps.

Transport
---------

``stdio`` is the default — universal for desktop MCP hosts. ``sse``
(HTTP + Server-Sent Events) is available for hosted deployments; see
:func:`serve_sse` and ``hosted/README.md``.
"""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import json
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, cast

from theogony import __version__
from theogony.agents.factory import build_llm_or_offline
from theogony.agents.llm import LLMProvider, OfflineLLMProvider
from theogony.agents.mnemosyne_classifier import build_mnemosyne_classifier
from theogony.chronicle.append_fragments import append_text_fragments
from theogony.config.logging import get_logger, setup_logging
from theogony.config.settings import McpAppendSettings, Settings
from theogony.core.store import KnowledgeStore
from theogony.curiosity.stub_detector import StubDetector
from theogony.extraction.audit import ExtractionAuditLog
from theogony.extraction.embedding import LocalSentenceTransformerEmbedder
from theogony.extraction.wikidata_cache import WikidataCache
from theogony.memory.edge_pheromone import EdgePheromoneTracker
from theogony.memory.relevance import RelevanceTracker
from theogony.mesh import frames
from theogony.mesh.ingestion.kadmos_v2 import MeshParagraphReader
from theogony.mesh.ingestion.reading_schemas import (
    ParagraphReadingOutput,
    normalize_reading_payload,
)
from theogony.mesh.ingestion.replay import (
    MIN_PARAGRAPH_CHARS,
    ReplayReadingProvider,
    paragraphs_of,
)
from theogony.mesh.retrieval.constellation import constellation_verdict, render_constellation
from theogony.mesh.retrieval.defaults import DEFAULT_TOP_K
from theogony.mesh.retrieval.retrieve import retrieve
from theogony.mesh.runtime.oneiros_tick import MeshRuntime, mesh_workspace_exists
from theogony.reporting.models import MeshQueryRunReport, OneirosTickReport
from theogony.reporting.writer import RUN_REPORT_TYPE_SUBDIRS, RunReportWriter
from theogony.retrieval.constellation import ConstellationAssembler
from theogony.retrieval.pipeline import QueryPipeline
from theogony.retrieval.spreading_activation_retrieval import SpreadingActivationRetriever
from theogony.retrieval.synthesize import OfflineAnswerSynthesizer
from theogony.retrieval.synthesizer_factory import build_synthesizer
from theogony.stores.memory import InMemoryKnowledgeStore

if TYPE_CHECKING:  # pragma: no cover
    # FastAPI is an optional extra, imported lazily at the call site below. Naming
    # the real type here (rather than `object`) keeps the runtime import lazy while
    # letting the type checker see through `.state` assignments and the Mount().
    from fastapi import FastAPI

log = get_logger("mcp.server")


_INSTALL_HINT = (
    'Theogony MCP server requires the `mcp` extra. Install with: pip install -e ".[mcp]"'
)

_OFFLINE_NOTE = (
    "No language model is configured, so `answer` is a citation list assembled "
    "from the constellation — nothing in it is generated. The constellation is "
    "complete either way: retrieval needs no LLM. If you are a language model, "
    "it is what you came for; pass synthesize=false to skip the answer entirely."
)


@dataclass
class McpResources:
    """Long-lived resources owned by the MCP lifespan.

    Mirrors ``app.state`` from :func:`theogony.api.app.lifespan`: one
    owner per Settings / audit log / Wikidata cache / embedder / LLM /
    store / report writer. Held for the duration of one transport
    session; cleanly torn down on disconnect or SIGTERM.

    ``llm_unavailable_reason`` is set when the configured provider could not be
    built (no API key). The server still starts and :func:`tool_ask` still
    answers: retrieval runs, the constellation is returned in full, and the
    answer is the offline citation list, labelled as such. Until PHX-1111 this
    case blocked the tool — and, without ``--seed``, crashed the server before
    its handshake — so an agent without an OpenAI account could not get a single
    constellation out of the system.
    """

    settings: Settings
    audit: ExtractionAuditLog
    wd_cache: WikidataCache | None
    embedder: LocalSentenceTransformerEmbedder
    llm: LLMProvider
    store: KnowledgeStore
    report_writer: RunReportWriter
    llm_unavailable_reason: str | None = None
    #: The MESH workspace behind ``mesh_ask`` / ``mesh_status``, or ``None``
    #: when the session was started without one (PHX-1112).
    mesh: MeshRuntime | None = None
    #: Paragraphs ``mesh_append`` has written this session; every
    #: ``_MESH_APPEND_COMPACT_EVERY`` of them the workspace is compacted, as a
    #: corpus read compacts itself every two hundred paragraphs.
    mesh_appends: int = 0


@contextlib.asynccontextmanager
async def open_resources(
    *, seed_path: Path | None = None, mesh_root: Path | None = None
) -> AsyncIterator[McpResources]:
    """Open all long-lived resources for the MCP server.

    When ``seed_path`` is set, the dump is loaded into an in-memory store
    before traffic is accepted. When ``seed_path`` is ``None``, an empty
    in-memory store is used (Neo4j path retired).

    When ``mesh_root`` is set, the mesh workspace there is opened for the
    ``mesh_*`` tools. It must already exist — this never initialises one.

    Startup ordering: settings → logging → audit (sync open) →
    Wikidata cache (sync, optional) → embedder warm-up → LLM factory
    → store → report writer.

    Shutdown reverses the order. Each teardown is wrapped in
    ``contextlib.suppress(Exception)`` so a failure in one cleanup does
    not block the others; the lifecycle log captures completion either
    way.
    """
    settings = Settings()
    setup_logging(settings)

    # The mesh first, before anything is opened: both refusals need nothing but
    # the path and the settings, and a refusal must not leave an audit handle or
    # a loaded embedder behind. The caller asked for a mesh by name; starting
    # without it, or with one this server cannot query, would answer every
    # mesh_ask of the session with an apology (PHX-1112).
    mesh: MeshRuntime | None = None
    if mesh_root is not None:
        if not mesh_workspace_exists(mesh_root):
            raise RuntimeError(
                f"no mesh workspace at {mesh_root} (no lance/consolidated_nodes.lance); "
                "`theogony mesh demo --root` builds one there without a key, `theogony mesh "
                "ingest` reads your own text (needs an LLM key), or point --mesh-root elsewhere"
            )
        mesh = MeshRuntime.open(mesh_root)
        if mesh.semantic_dim != settings.embedding.dim:
            raise RuntimeError(
                f"the workspace at {mesh.root} stores {mesh.semantic_dim}-dimensional vectors "
                f"and this server embeds with {settings.embedding.model_id} "
                f"({settings.embedding.dim} dimensions); a query vector in the wrong space "
                "finds nothing. Serve a workspace built with the configured embedder, or "
                "query this one with `theogony mesh ask --embedder ...`."
            )
        log.info(
            "mcp lifespan: mesh workspace %s (%d consolidated nodes, %d edges, "
            "semantic_dim=%d, frame_dim=%d)",
            mesh.root,
            mesh.nodes.consolidated_count(),
            mesh.edges.count_rows(),
            mesh.semantic_dim,
            mesh.frame_dim,
        )

    audit = ExtractionAuditLog(settings.data_dir / "audit.sqlite")
    audit.__enter__()

    wd_cache: WikidataCache | None = None
    if settings.wikidata_cache.enabled:
        wd_cache = WikidataCache(settings.wikidata_cache_path)
        wd_cache.__enter__()

    embedder = LocalSentenceTransformerEmbedder(
        model_id=settings.embedding.model_id,
        dim=settings.embedding.dim,
    )
    await embedder.embed("warmup")

    store: KnowledgeStore

    if seed_path is not None:
        from theogony.core.model import KnowledgeEdge, KnowledgeNode
        from theogony.docs_ingest.dump import DumpError, read_dump

        store = InMemoryKnowledgeStore()
        try:
            _, nodes, edges = read_dump(seed_path)
        except DumpError as exc:
            log.error("mcp seed load failed: %s", exc)
            raise RuntimeError(f"could not read chronicle dump: {exc}") from exc
        node_objs = [n for n in nodes if isinstance(n, KnowledgeNode)]
        edge_objs = [e for e in edges if isinstance(e, KnowledgeEdge)]
        await store.batch_upsert_nodes(node_objs)
        await store.batch_upsert_edges(edge_objs)
        log.info(
            "mcp lifespan: seeded in-memory store (%d nodes, %d edges)",
            len(node_objs),
            len(edge_objs),
        )
    else:
        store = InMemoryKnowledgeStore()

    # Never a reason not to start: an MCP host that gets no handshake learns
    # nothing, and the constellation needs no language model (PHX-1111).
    # PHX-1136: the configured provider with its fallback and no spend limit. pantheon_ask's
    # synthesis is one call per question a host asks;
    # a limit bounds a run, and needs a provider that can price a call's worst
    # case, which the default (OpenAI) cannot.
    llm, llm_unavailable_reason = build_llm_or_offline(settings)

    report_writer = RunReportWriter(settings.run_reports_dir)

    h = await store.health()
    log.info(
        "mcp lifespan: startup complete (store=%s embedding_dim=%d)",
        h.get("backend"),
        settings.embedding.dim,
    )
    try:
        yield McpResources(
            settings=settings,
            audit=audit,
            wd_cache=wd_cache,
            embedder=embedder,
            llm=llm,
            store=store,
            report_writer=report_writer,
            llm_unavailable_reason=llm_unavailable_reason,
            mesh=mesh,
        )
    finally:
        with contextlib.suppress(Exception):
            pass
        if hasattr(llm, "aclose"):
            with contextlib.suppress(Exception):
                await llm.aclose()
        if wd_cache is not None:
            with contextlib.suppress(Exception):
                wd_cache.__exit__(None, None, None)
        with contextlib.suppress(Exception):
            audit.__exit__(None, None, None)
        log.info("mcp lifespan: shutdown complete")


# --------------------------------------------------------------------------
# Tool implementations (separated from server registration so they're
# independently unit-testable with a stub McpResources)
# --------------------------------------------------------------------------


def _answers_offline(res: McpResources) -> bool:
    """No language model behind this session: provider `stub`, or no usable key."""
    return res.settings.llm.provider == "stub" or isinstance(res.llm, OfflineLLMProvider)


def _build_query_pipeline(res: McpResources, *, offline: bool = False) -> QueryPipeline:
    settings = res.settings
    mnemosyne = build_mnemosyne_classifier(settings, res.llm)
    return QueryPipeline(
        embedder=res.embedder,
        retriever=SpreadingActivationRetriever(res.store, res.embedder),
        assembler=ConstellationAssembler(res.store),
        synthesizer=(
            OfflineAnswerSynthesizer(top_n=settings.llm.offline_top_n_citations)
            if offline
            else build_synthesizer(settings, res.llm, audit_log=res.audit)
        ),
        relevance=RelevanceTracker(
            res.store,
            relevance_delta=settings.relevance.relevance_delta,
        ),
        settings=settings,
        report_writer=res.report_writer,
        edge_pheromone=EdgePheromoneTracker(
            res.store,
            delta=settings.relevance.edge_pheromone_delta,
        ),
        stub_detector=StubDetector(settings.curiosity.stub_thresholds),
        mnemosyne=mnemosyne,
        entry_planner_llm=res.llm,
    )


def _count_reports(res: McpResources, rtype: str) -> int:
    d = res.settings.run_reports_dir / rtype
    if not d.exists():
        return 0
    return sum(1 for p in d.iterdir() if p.is_file() and p.suffix == ".json")


def _parse_pheromone_mode(
    raw: str | None,
) -> Literal["follow", "ignore", "invert"]:
    if raw is None or raw == "":
        return "follow"
    if raw in ("follow", "ignore", "invert"):
        return cast(Literal["follow", "ignore", "invert"], raw)
    raise ValueError(f"pheromone_mode must be one of follow, ignore, invert; got {raw!r}")


async def tool_ask(
    res: McpResources,
    *,
    q: str,
    k: int = 10,
    hops: int = 2,
    pheromone_mode: str | None = None,
    thinking_max: int | None = None,
    synthesize: bool = True,
) -> dict[str, Any]:
    """Run :func:`pantheon_ask` and return the JSON-serialisable payload.

    ``answer_mode`` says what ``answer`` is: ``"llm"`` (synthesised prose),
    ``"offline"`` (a citation list assembled from the constellation, because no
    LLM is configured) or ``"none"`` (the caller passed ``synthesize=false``).
    The constellation is identical in all three — it is the retrieval result,
    and retrieval never needed a language model.
    """
    try:
        mode = _parse_pheromone_mode(pheromone_mode)
    except ValueError as exc:
        return {"error": str(exc)}
    llm_is_offline = _answers_offline(res)
    offline = llm_is_offline or not synthesize
    pipeline = _build_query_pipeline(res, offline=offline)
    result = await pipeline.ask(
        q,
        layer=None,
        k=k,
        hops=hops,
        pheromone_mode=mode,
        thinking_max=thinking_max,
    )
    answer_mode = "none" if not synthesize else ("offline" if llm_is_offline else "llm")
    payload: dict[str, Any] = {
        "answer": result.answer.text if synthesize else None,
        "answer_mode": answer_mode,
        "cited_node_ids": list(result.answer.cited_node_ids),
        "verdict": result.report.verdict,
        "verdict_reasoning": result.report.verdict_reasoning,
        "run_id": result.report.run_id,
        "constellation": {
            "query": result.constellation.query,
            "nodes": [n.model_dump(mode="json") for n in result.constellation.nodes],
            "edges": [e.model_dump(mode="json") for e in result.constellation.edges],
            "gaps": list(result.constellation.gaps),
            "path": result.constellation.path,
        },
        "synthesis": {
            "input_tokens": result.report.synthesis.input_tokens,
            "output_tokens": result.report.synthesis.output_tokens,
            "cost_eur": result.report.synthesis.cost_eur,
            "latency_ms": result.report.synthesis.latency_ms,
        },
    }
    if answer_mode == "offline":
        payload["note"] = _OFFLINE_NOTE
    return payload


async def tool_node(res: McpResources, *, node_id: str) -> dict[str, Any]:
    """Run :func:`pantheon_node` and return the JSON-serialisable payload."""
    record = await res.store.get_node(node_id)
    if record is None:
        return {"error": f"no node with id {node_id!r}"}
    neighborhood = await res.store.get_neighborhood(node_id, depth=1, min_weight=0.3)
    return {
        "node": {
            "id": record.id,
            "label": record.label,
            "node_type": record.node_type.value,
            "description": record.description,
            "external_ids": dict(record.external_ids),
            "resolution_tier": record.resolution_tier,
            "scores": {
                "confidence": record.scores.confidence,
                "relevance": record.scores.relevance,
                "connectivity": record.scores.connectivity,
                "freshness": record.scores.freshness,
            },
            "source": {
                "source_type": record.source_ref.source_type,
                "identifier": record.source_ref.identifier,
                "location": record.source_ref.location,
            },
        },
        "neighborhood": {
            "nodes": [n.model_dump(mode="json") for n in neighborhood.nodes],
            "edges": [e.model_dump(mode="json") for e in neighborhood.edges],
        },
    }


async def tool_chronicle_append(
    res: McpResources,
    *,
    fragments: list[dict[str, Any]],
    context_note: str | None = None,
) -> dict[str, Any]:
    """Upsert a small batch of agent-authored text fragments as nodes."""
    if res.embedder is None:
        return {"error": "no embedder configured on this MCP session"}
    return await append_text_fragments(
        settings=res.settings,
        store=res.store,
        embedder=res.embedder,
        fragments=fragments,
        context_note=context_note,
        origin="pantheon_chronicle_append",
    )


def _morpheus_proposals_recent(settings: Settings) -> int:
    """Edges proposed in the latest Oneiros tick with a Morpheus block (W4)."""
    writer = RunReportWriter(settings.run_reports_dir)
    latest = writer.most_recent("oneiros")
    if not isinstance(latest, OneirosTickReport) or latest.morpheus is None:
        return 0
    return latest.morpheus.edges_proposed


async def tool_status(res: McpResources) -> dict[str, Any]:
    """Run :func:`pantheon_status` and return the JSON-serialisable payload."""
    health = await res.store.health()
    return {
        "version": __version__,
        "store": str(health.get("backend", "unknown")),
        "llm_provider": res.settings.llm.provider,
        "llm_model": res.settings.llm.model_id,
        "llm_available": not _answers_offline(res),
        "answer_mode": "offline" if _answers_offline(res) else "llm",
        "embedding_model": res.settings.embedding.model_id,
        "embedding_dim": res.settings.embedding.dim,
        "morpheus_proposals_recent": _morpheus_proposals_recent(res.settings),
        "report_counts": {rtype: _count_reports(res, rtype) for rtype in RUN_REPORT_TYPE_SUBDIRS},
        # Where the measured work lives, and whether this session can reach it.
        "mesh": {
            "available": res.mesh is not None,
            "root": None if res.mesh is None else str(res.mesh.root),
        },
    }


def tool_reports_list(
    res: McpResources, *, report_type: str = "", last: int = 20
) -> list[dict[str, Any]]:
    """Run :func:`pantheon_reports_list` and return the row list."""
    types_to_scan = [report_type] if report_type else list(RUN_REPORT_TYPE_SUBDIRS)
    rows: list[dict[str, Any]] = []
    for rtype in types_to_scan:
        d = res.settings.run_reports_dir / rtype
        if not d.exists():
            continue
        for path in sorted(
            (p for p in d.iterdir() if p.is_file() and p.suffix == ".json"),
            key=lambda p: p.stem,
            reverse=True,
        ):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            rows.append(
                {
                    "run_id": payload.get("run_id", path.stem),
                    "type": payload.get("report_type", rtype),
                    "verdict": payload.get("verdict", "?"),
                    "status": payload.get("status", "?"),
                    "duration_s": payload.get("duration_s", 0.0),
                }
            )
    rows.sort(key=lambda r: r["run_id"], reverse=True)
    return rows[:last]


def tool_reports_show(res: McpResources, *, run_id: str) -> dict[str, Any]:
    """Run :func:`pantheon_reports_show` and return the report JSON or an error."""
    for rtype in RUN_REPORT_TYPE_SUBDIRS:
        d = res.settings.run_reports_dir / rtype
        if not d.exists():
            continue
        exact = d / f"{run_id}.json"
        if exact.exists():
            payload: dict[str, Any] = json.loads(exact.read_text(encoding="utf-8"))
            return payload
        # Prefix match within this directory
        for p in d.iterdir():
            if p.is_file() and p.suffix == ".json" and p.stem.startswith(run_id):
                prefix_payload: dict[str, Any] = json.loads(p.read_text(encoding="utf-8"))
                return prefix_payload
    return {"error": f"no report found for run_id={run_id!r}"}


# --------------------------------------------------------------------------
# MESH tools (PHX-1112) — the substrate everything measured since July lives in
# --------------------------------------------------------------------------

# The budget the descriptor promises. mcp 2.x validates the request envelope,
# not a tool's inputSchema, so the promise has to be kept here as well.
_MESH_ASK_MAX_TOP_K = 200

_MESH_NOTE = (
    "Nothing on this path is generated. `constellation` is what Spreading "
    "Activation returned over the mesh; `material` is the same constellation "
    "rendered as the text the answer benchmark measured "
    "(docs/etappes/qa_constellation.md); no language model was called."
)


def _mesh_unavailable(res: McpResources) -> str:
    return (
        "No mesh workspace is open on this server, so the mesh tools have nothing to "
        f"serve. `theogony mesh demo` builds one at {res.settings.data_dir / 'mesh'} in about "
        "a minute from the bundled Kadmos readings of Hesiod's Theogony — no API key — and "
        "`theogony mcp` serves it from there on; `theogony mesh ingest` reads a text of your "
        "own (that needs an LLM key); --mesh-root names another workspace. The pantheon_* "
        "tools work without any of this."
    )


def _mesh_problem(res: McpResources) -> str | None:
    """Why ``mesh_ask`` cannot run on this session, or ``None`` when it can."""
    if res.mesh is None:
        return _mesh_unavailable(res)
    if res.mesh.semantic_dim != res.embedder.dim:
        return (
            f"the workspace at {res.mesh.root} stores {res.mesh.semantic_dim}-dimensional "
            f"vectors and this server embeds queries with {res.embedder.model_id} "
            f"({res.embedder.dim} dimensions); a query vector in the wrong space finds "
            "nothing. Query it with `theogony mesh ask --embedder ...` instead, or serve "
            "a workspace built with the configured embedder."
        )
    return None


def tool_mesh_status(res: McpResources) -> dict[str, Any]:
    """Run :func:`mesh_status` and return the JSON-serialisable payload."""
    mesh = res.mesh
    if mesh is None:
        return {"error": _mesh_unavailable(res)}
    last_tick = mesh.last_tick_at()
    return {
        "mesh_root": str(mesh.root),
        "chunk_nodes": mesh.nodes.chunk_count(),
        "consolidated_nodes": mesh.nodes.consolidated_count(),
        "mesh_edges": mesh.edges.count_rows(),
        "delta_buffer_pending": mesh.edges.delta.pending(),
        "tick_count": mesh.tick_count(),
        "last_tick_at": None if last_tick is None else last_tick.isoformat(),
        "semantic_dim": mesh.semantic_dim,
        "frame_dim": mesh.frame_dim,
        "embedder": {
            "model_id": res.embedder.model_id,
            "dim": res.embedder.dim,
            "matches_workspace": res.embedder.dim == mesh.semantic_dim,
        },
        "frame_profiles": sorted(frames.QUERY_PROFILES),
        "llm_on_path": False,
    }


async def tool_mesh_ask(
    res: McpResources,
    *,
    q: str,
    top_k: int = DEFAULT_TOP_K,
    frame_profile: str = "any",
    typed_only: bool = True,
) -> dict[str, Any]:
    """Run :func:`mesh_ask` and return the JSON-serialisable payload.

    The same call ``theogony mesh ask`` makes — embed, diversified injection,
    Spreading Activation, assembly — with the shipped defaults, and the same
    ``MeshQueryRunReport`` written. ``material`` is
    :func:`render_constellation` of the result: entities, then the typed
    relations touching a seed, without the structural descriptors unless
    ``typed_only`` is false. That rendering, not the raw constellation, is
    what scored +3.6 exact match over the same entities without edges on
    2WikiMultihopQA (PHX-1110), so a caller that wants the measured thing
    gets it verbatim and a caller that wants the structure gets that too.

    ``frame_profile`` routes the propagation through the epistemic frames
    PHX-1107 added — ``contradiction`` attenuates settled claims and admits
    the disputed and refuted; ``any`` is no routing at all.
    """
    problem = _mesh_problem(res)
    if problem is not None:
        return {"error": problem}
    if frame_profile not in frames.QUERY_PROFILES:
        return {
            "error": (
                f"frame_profile must be one of {sorted(frames.QUERY_PROFILES)}; "
                f"got {frame_profile!r}"
            )
        }
    if not q.strip():
        return {"error": "q must be a non-empty question"}
    if not 1 <= top_k <= _MESH_ASK_MAX_TOP_K:
        return {"error": f"top_k must be between 1 and {_MESH_ASK_MAX_TOP_K}; got {top_k}"}
    mesh = res.mesh
    assert mesh is not None  # _mesh_problem checked
    started_at = datetime.now(UTC)
    t_embed = time.perf_counter()
    vector = (await res.embedder.embed_many([q]))[0]
    embed_ms = int((time.perf_counter() - t_embed) * 1000.0)

    requested = frames.query_frame(frame_profile, dim=mesh.frame_dim)
    active_frame = requested if any(abs(v) > 0.0 for v in requested) else None
    # Torch and Lance work, synchronous by nature; off the loop so that pings,
    # cancellations and a second SSE session are answered while it runs. The
    # first call of a session also builds the CSR from the whole edge table.
    result = await asyncio.to_thread(
        retrieve, mesh, vector, top_k=top_k, query=q, query_frame=active_frame
    )
    c = result.constellation
    finished_at = datetime.now(UTC)

    verdict, reasoning = constellation_verdict(c)
    report = MeshQueryRunReport(
        started_at=started_at,
        finished_at=finished_at,
        duration_s=(finished_at - started_at).total_seconds(),
        status="completed",
        verdict=verdict,
        verdict_reasoning=f"{reasoning} (embedder={res.embedder.model_id}, via mcp)",
        query=q,
        query_length_chars=len(q),
        embedding_duration_ms=embed_ms,
        operator=result.operator,
        frame_routed=result.frame_routed,
        ann_hit_count=result.ann_hit_count,
        seed_count=len(result.seed_node_ids),
        seed_node_ids=result.seed_node_ids,
        constellation_node_count=len(c.nodes),
        constellation_edge_count=len(c.edges),
        source_anchor_count=len(c.source_anchor_ids),
        gaps_identified=len(c.gaps),
        csr_duration_ms=int(result.timings_ms.get("csr_ms", 0.0)),
        ann_duration_ms=int(result.timings_ms.get("ann_ms", 0.0)),
        propagate_duration_ms=int(result.timings_ms.get("propagate_ms", 0.0)),
        assemble_duration_ms=int(result.timings_ms.get("assemble_ms", 0.0)),
        cited_node_ids=[node.node_id for node in c.nodes],
    )
    if res.report_writer is not None:
        res.report_writer.write(report)

    return {
        "query": q,
        "mesh_root": str(mesh.root),
        "frame_profile": frame_profile,
        "constellation": c.model_dump(mode="json"),
        "material": render_constellation(c, typed_only=typed_only),
        "material_typed_only": typed_only,
        "verdict": verdict,
        "verdict_reasoning": reasoning,
        "run_id": report.run_id,
        "nodes_fired": result.nodes_fired,
        "timings_ms": {
            "embed": embed_ms,
            **{k.removesuffix("_ms"): round(v, 1) for k, v in result.timings_ms.items()},
        },
        "note": _MESH_NOTE,
    }


# The bounds the descriptor promises. mcp 2.x validates the request envelope,
# not a tool's inputSchema, so each is also kept here. Text, title and the
# reading's total size take the Gen-1 append's settings; the rest are the
# budgets of one paragraph's reading — a hundred concepts is more than Kadmos
# has ever found in one.
_MESH_APPEND_MAX_TEXT_CHARS = McpAppendSettings().max_body_chars_per_fragment
_MESH_APPEND_MAX_ANCHOR_CHARS = 500
_MESH_APPEND_MAX_CONCEPTS = 100
_MESH_APPEND_MAX_RELATIONS = 300
_MESH_APPEND_COMPACT_EVERY = 50

_MESH_APPEND_NOTE = (
    "Written through the shipped reader with your reading in place of a language "
    "model's: the paragraph is one chunk, each concept an entity (merged with an "
    "existing one when the identity resolver recognises it), each relation a typed "
    "edge, the stance a frame. Nothing judged the claims — the schema was checked, "
    "the content was not (docs/IMMUNE_SYSTEM.md: verification is post-hoc). "
    "Provenance is `mcp_agent`; the write persists in the workspace and the next "
    "`mesh_ask` can reach it."
)


async def tool_mesh_append(
    res: McpResources,
    *,
    text: str,
    reading: dict[str, Any],
    title: str | None = None,
    anchor: str | None = None,
) -> dict[str, Any]:
    """Run :func:`mesh_append` and return the JSON-serialisable payload.

    The caller is the language model: it hands over the paragraph and the
    reading Kadmos would have produced for it, in the reader's schema. The
    reading is validated the way the reader validates a model's reply and
    replayed through `MeshParagraphReader` (PHX-1110's replay, PHX-1112's
    demo path), so what lands in the mesh is what a live read would have
    written — the agent's reading, not a server-side model's. Bounded: the
    text by the Gen-1 append's fragment cap, the title by its title cap, the
    reading by its total-body cap and by a hundred concepts and three hundred
    relations per paragraph.
    """
    problem = _mesh_problem(res)
    if problem is not None:
        return {"error": problem}
    caps = res.settings.mcp_append
    if not caps.enabled:
        return {"error": "appending is disabled (THEOGONY_MCP_APPEND__ENABLED=false)"}
    paragraph = (text or "").strip()
    # The reader's own split decides what one paragraph is — a blank line that
    # holds a space or a tab, or CRLF, splits for the reader but not for a
    # substring test, and the replay key must be the string the reader sends.
    if paragraphs_of(paragraph) != [paragraph]:
        return {
            "error": (
                f"text must be one paragraph of at least {MIN_PARAGRAPH_CHARS} characters, "
                "as the reader splits them (a blank line, whitespace or CRLF included, starts "
                "a new paragraph); call once per paragraph"
            )
        }
    if len(paragraph) > caps.max_body_chars_per_fragment:
        return {
            "error": (
                f"text is {len(paragraph)} characters; the cap is "
                f"{caps.max_body_chars_per_fragment}"
            )
        }
    source_identifier = f"mcp_agent:{datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ')}"
    title_s = (title or paragraph[:60]).strip()
    anchor_s = (anchor or source_identifier).strip()
    if len(title_s) > caps.max_title_chars:
        return {"error": f"title is {len(title_s)} characters; the cap is {caps.max_title_chars}"}
    if len(anchor_s) > _MESH_APPEND_MAX_ANCHOR_CHARS:
        return {
            "error": (
                f"anchor is {len(anchor_s)} characters; the cap is {_MESH_APPEND_MAX_ANCHOR_CHARS}"
            )
        }
    if not isinstance(reading, dict):
        return {
            "error": "reading must be an object with concepts, relations, paragraph_concept, stance"
        }
    reading_chars = len(json.dumps(reading))
    if reading_chars > caps.max_total_body_chars:
        return {
            "error": (
                f"reading is {reading_chars} characters of JSON; the cap is "
                f"{caps.max_total_body_chars}"
            )
        }
    try:
        validated = ParagraphReadingOutput.model_validate(normalize_reading_payload(reading))
    except Exception as exc:  # noqa: BLE001 - the schema error is the answer
        return {"error": f"reading does not fit the reader's schema: {exc}"}
    if not validated.concepts:
        return {"error": "reading names no concept; a paragraph with no concept writes nothing"}
    if len(validated.concepts) > _MESH_APPEND_MAX_CONCEPTS:
        return {
            "error": (
                f"reading names {len(validated.concepts)} concepts; the cap is "
                f"{_MESH_APPEND_MAX_CONCEPTS} per paragraph"
            )
        }
    if len(validated.relations) > _MESH_APPEND_MAX_RELATIONS:
        return {
            "error": (
                f"reading has {len(validated.relations)} relations; the cap is "
                f"{_MESH_APPEND_MAX_RELATIONS} per paragraph"
            )
        }
    # The reader drops a relation whose endpoint is not one of the paragraph's
    # concepts, silently; refusing here puts the labels in front of the caller
    # before anything is written.
    labels = {c.label for c in validated.concepts}
    dangling = sorted(
        {end for r in validated.relations for end in (r.source, r.target) if end not in labels}
    )
    if dangling:
        return {
            "error": (
                "every relation's source and target must be one of the reading's concept "
                f"labels; not among them: {dangling}"
            )
        }
    mesh = res.mesh
    assert mesh is not None  # _mesh_problem checked
    provider = ReplayReadingProvider({paragraph: validated.model_dump()}, model_id="mcp-agent")
    reader = MeshParagraphReader(
        mesh,
        llm=provider,
        settings=res.settings,
        compact_every=0,
        embedder=res.embedder,
        connectivity_metrics=False,
    )
    # The reader embeds through a worker thread of its own and writes Lance
    # synchronously in between; one paragraph is well under a second.
    try:
        report = await reader.read_text(
            text=paragraph,
            source_type="mcp_agent",
            source_identifier=source_identifier,
            title=title_s,
            anchor=anchor_s,
        )
    except Exception as exc:  # noqa: BLE001 - the caller gets the run's report instead
        # A raise used to reach the caller as one exception string, with no way
        # to find what had already been written: the source anchor, the chunk,
        # perhaps some nodes. The reader now writes a failure report for the run;
        # its id is what the caller can hand on (PHX-1116).
        mesh.invalidate_csr_cache()
        failed = reader.failure_report
        report_written = reader.failure_report_path is not None
        raised = f"the read raised {type(exc).__name__}: {exc}"
        if failed is not None and report_written:
            message = f"{raised}; see run_id"
        elif failed is not None:
            message = (
                f"{raised}; its failure report could not be written: {reader.failure_report_error}"
            )
        else:
            message = f"{raised}; no failure report could be built"
        return {
            "error": message,
            # An id that leads to no report is not handed out.
            "run_id": failed.run_id if failed is not None and report_written else None,
            "report_written": report_written,
            "verdict": "failed",
            "source_identifier": source_identifier,
            # What the store holds of this call, counted from its tables; what the
            # reading held is under `read` — a relation in an unwritten buffer is
            # read, not written.
            "written": (
                {
                    "nodes_upserted": failed.store.nodes_upserted,
                    "edges_upserted": failed.store.edges_upserted,
                }
                if failed is not None
                else None
            ),
            "read": (
                {"concepts": failed.ner.total_mentions, "relations": failed.relations.parsed_ok}
                if failed is not None
                else None
            ),
        }
    mesh.invalidate_csr_cache()
    res.mesh_appends += 1
    if res.mesh_appends % _MESH_APPEND_COMPACT_EVERY == 0:
        mesh.compact()
    written = {
        "paragraphs": report.get("paragraphs"),
        "concepts": report.get("concepts"),
        "relations": report.get("relations"),
        "paragraph_concept_nodes": report.get("paragraph_concept_nodes"),
        "stances": report.get("stances"),
        "contradiction_edges": report.get("contradiction_edges"),
    }
    if provider.misses or report.get("verdict") == "failed" or not report.get("concepts"):
        # A failed read is a failed call. What did land — the source anchor, a
        # chunk — is named, not hidden, and the report says the same.
        return {
            "error": (
                "the reader applied none of the reading: the paragraph the reader split "
                "out did not match the one given, or the read failed; see run_id"
            ),
            "run_id": report.get("report_run_id"),
            "verdict": report.get("verdict"),
            "source_identifier": source_identifier,
            "written": written,
        }
    return {
        "source_identifier": source_identifier,
        "source_anchor_id": report.get("source_anchor_id"),
        "run_id": report.get("report_run_id"),
        "verdict": report.get("verdict"),
        "written": written,
        "mesh": {
            "consolidated_nodes": mesh.nodes.consolidated_count(),
            "mesh_edges": mesh.edges.count_rows(),
        },
        "note": _MESH_APPEND_NOTE,
    }


# --------------------------------------------------------------------------
# Tool descriptors — single source of truth for ``tools/list``
# --------------------------------------------------------------------------


def _tool_descriptors() -> list[dict[str, Any]]:
    """Return the JSON-Schema tool descriptors registered with MCP.

    Kept module-private so the mcp SDK import stays inside
    :func:`build_server` (and the descriptors stay testable without
    pulling the SDK).
    """
    return [
        {
            "name": "pantheon_ask",
            "description": (
                "Ask the Chronik a question. Returns a cited, verdict-anchored "
                "answer with the slim Constellation that produced it. Every "
                "cited node id can be passed to `pantheon_node` for a Hover-Lupe "
                "expansion. Use this whenever you want grounded, inspectable "
                "knowledge instead of unverified model recall. Works without any "
                "API key: the constellation is always returned in full, and "
                "`answer_mode` says whether `answer` is LLM prose, an offline "
                "citation list, or omitted."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "q": {
                        "type": "string",
                        "description": "The natural-language question.",
                        "minLength": 1,
                        "maxLength": 2000,
                    },
                    "k": {
                        "type": "integer",
                        "description": "Number of seed nodes (default 10, max 50).",
                        "minimum": 1,
                        "maximum": 50,
                        "default": 10,
                    },
                    "hops": {
                        "type": "integer",
                        "description": "Graph expansion depth (default 2, max 4).",
                        "minimum": 0,
                        "maximum": 4,
                        "default": 2,
                    },
                    "pheromone_mode": {
                        "type": "string",
                        "description": (
                            "How edge pheromone deltas affect traversal weights: "
                            "`follow` (default), `ignore`, or `invert`."
                        ),
                        "enum": ["follow", "ignore", "invert"],
                        "default": "follow",
                    },
                    "thinking_max": {
                        "type": "integer",
                        "description": (
                            "Optional cap on extra post-retrieval 'thinking' rounds "
                            "(0–8) after the first synthesis; omit to use "
                            "settings.retrieval.chronicle_thinking.max_rounds."
                        ),
                        "minimum": 0,
                        "maximum": 8,
                    },
                    "synthesize": {
                        "type": "boolean",
                        "description": (
                            "Set false to get the constellation only. If you are a "
                            "language model, this is usually what you want: you do the "
                            "reasoning, the Chronik supplies the structure and its sources."
                        ),
                        "default": True,
                    },
                },
                "required": ["q"],
                "additionalProperties": False,
            },
        },
        {
            "name": "pantheon_node",
            "description": (
                "Hover-Lupe: fetch a node and its depth-1 neighborhood. Use "
                "this to recursively explore an entity returned by "
                "`pantheon_ask` — every neighbor's id can itself be passed "
                "back to `pantheon_node`."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "node_id": {
                        "type": "string",
                        "description": (
                            "An AKA-… node id, typically from `pantheon_ask` cited_node_ids."
                        ),
                        "minLength": 1,
                    },
                },
                "required": ["node_id"],
                "additionalProperties": False,
            },
        },
        {
            "name": "pantheon_status",
            "description": (
                "Return Theogony's current configuration and report counts. "
                "Useful to confirm which model, store backend, embedding "
                "model, and corpus the Chronik is currently configured "
                "against."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
        {
            "name": "pantheon_reports_list",
            "description": (
                "List recent run reports (ingest, query, oneiros, clustering, "
                "blindspot, mnemosyne, curiosity, chronos, nemesis, eris, mnemosyne_conductor). "
                "The Chronik's honest retrospective surface — every answer it "
                "produced, every ingest it ran, every Oneiros tick, clustering "
                "and blind-spot / Mnemosyne aggregation passes."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "report_type": {
                        "type": "string",
                        "description": (
                            "Filter by type (run report subdirectory name). "
                            "Empty string = all types."
                        ),
                        "enum": ["", *RUN_REPORT_TYPE_SUBDIRS],
                        "default": "",
                    },
                    "last": {
                        "type": "integer",
                        "description": "Maximum reports to return, newest first.",
                        "minimum": 1,
                        "maximum": 200,
                        "default": 20,
                    },
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "pantheon_reports_show",
            "description": (
                "Return a single run report's full JSON. The run_id can be a "
                "full ULID or a unique prefix."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "run_id": {
                        "type": "string",
                        "description": "A run_id (full ULID or unique prefix).",
                        "minLength": 1,
                    },
                },
                "required": ["run_id"],
                "additionalProperties": False,
            },
        },
        {
            "name": "pantheon_chronicle_append",
            "description": (
                "Append short curated text to the Chronik as new knowledge nodes "
                "(embedded, ``mcp_agent`` provenance, ``hypothesized`` status). "
                "Hard size limits apply. Persists when the server uses Neo4j; "
                "with the bundled in-memory seed, data survives until process "
                "restart. Not a full book ingest — use the API/CLI ingest for that."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "fragments": {
                        "type": "array",
                        "description": (
                            "Each item is a short title plus body text to store as one node."
                        ),
                        "minItems": 1,
                        "maxItems": 50,
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {
                                    "type": "string",
                                    "description": "Short label / heading for the fragment.",
                                    "minLength": 1,
                                    "maxLength": 500,
                                },
                                "body": {
                                    "type": "string",
                                    "description": "Main text content stored as node.description.",
                                    "minLength": 1,
                                    "maxLength": 50000,
                                },
                            },
                            "required": ["title", "body"],
                            "additionalProperties": False,
                        },
                    },
                    "context_note": {
                        "type": "string",
                        "description": (
                            "Optional free-text note stored on every node in this "
                            "batch under properties.context_note (e.g. session intent)."
                        ),
                        "maxLength": 4000,
                    },
                },
                "required": ["fragments"],
                "additionalProperties": False,
            },
        },
        {
            "name": "mesh_ask",
            "description": (
                "Ask the MESH substrate — the vector-graph where everything this "
                "project has measured lives. Returns the Constellation that Spreading "
                "Activation produced: entities with descriptions and activation, the "
                "typed relations among them (those touching a seed first), source "
                "anchors, and the gaps the substrate admits — plus `material`, the same "
                "constellation rendered as the text the answer benchmark measured "
                "(+3.6 exact match over the same entities without edges on "
                "2WikiMultihopQA; docs/etappes/qa_constellation.md). No language model "
                "is on this path: you are the reader. Needs a mesh workspace — call "
                "`mesh_status` first; the error otherwise says how to get one."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "q": {
                        "type": "string",
                        "description": "The natural-language question.",
                        "minLength": 1,
                        "maxLength": 2000,
                    },
                    "top_k": {
                        "type": "integer",
                        "description": (
                            "Nodes in the Constellation (default 50, the measured budget; max 200)."
                        ),
                        "minimum": 1,
                        "maximum": _MESH_ASK_MAX_TOP_K,
                        "default": DEFAULT_TOP_K,
                    },
                    "frame_profile": {
                        "type": "string",
                        "description": (
                            "Epistemic frame to route the activation through: `any` "
                            "(default, no routing), `what_is`, `what_was_believed`, "
                            "`evidence`, or `contradiction` (attenuates settled claims, "
                            "admits the disputed, refuted and superseded)."
                        ),
                        "enum": sorted(frames.QUERY_PROFILES),
                        "default": "any",
                    },
                    "typed_only": {
                        "type": "boolean",
                        "description": (
                            "Leave the structural descriptors (co-mention, shares "
                            "entities, appears in source, ...) out of `material`. True is "
                            "the measured rendering; false reproduces the pre-PHX-1110 one. "
                            "The constellation itself is complete either way."
                        ),
                        "default": True,
                    },
                },
                "required": ["q"],
                "additionalProperties": False,
            },
        },
        {
            "name": "mesh_status",
            "description": (
                "Node, edge and tick counts of the mesh workspace this server opened, "
                "its vector dimensions, and whether the server's embedder matches "
                "them. Call it before `mesh_ask`; if no workspace is open it says how "
                "to get one."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
        {
            "name": "mesh_append",
            "description": (
                "Write one paragraph into the mesh with YOUR reading of it — the "
                "concepts it names, the relations among them, its epistemic stance — "
                "in the schema the reader uses for a language model's reply. The "
                "paragraph becomes a chunk, each concept an entity (merged with an "
                "existing one when the resolver recognises it), each relation a typed "
                "edge, the stance a frame; the write persists in the workspace and the "
                "next `mesh_ask` reaches it. No server-side language model runs: you "
                "are the reader. Nothing judges the claims — the schema is checked, "
                "the content is not; provenance is `mcp_agent`. Bounded: the text and "
                "title by the caps of `pantheon_chronicle_append`, the reading by its "
                "total-body cap and by 100 concepts and 300 relations per paragraph. "
                "Every relation's source and target must be one of the reading's concept "
                "labels, or the call is refused before anything is written."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": (
                            "One paragraph of text, the source of the reading. A blank line "
                            "(whitespace or CRLF included) starts a new paragraph and is refused; "
                            "call once per paragraph."
                        ),
                        "minLength": MIN_PARAGRAPH_CHARS,
                        "maxLength": _MESH_APPEND_MAX_TEXT_CHARS,
                    },
                    "reading": {
                        "type": "object",
                        "description": (
                            "Your reading of the paragraph: {concepts: [{label, entity_type "
                            "(person|place|org|disease|event|concept|date), tags: [str], "
                            "description}], relations: [{source, target (labels from "
                            "concepts), relation_descriptor (short verb, e.g. 'father_of'), "
                            "relation_kind (causal|hierarchy|attribute|semantic|contradicts|"
                            "supersedes), stance (current_claim|definition|historical_claim|"
                            "refuted_claim|hypothesis|observation|direct_quote|disputed|"
                            "superseded), rationale}], paragraph_concept: {label, "
                            "description, tags} | null, stance: the paragraph's stance}."
                        ),
                        "properties": {
                            "concepts": {"type": "array"},
                            "relations": {"type": "array"},
                            "paragraph_concept": {"type": ["object", "null"]},
                            "stance": {"type": "string"},
                        },
                        "required": ["concepts"],
                    },
                    "title": {
                        "type": "string",
                        "description": "Source anchor name (default: first words of the text).",
                        "maxLength": 240,
                    },
                    "anchor": {
                        "type": "string",
                        "description": (
                            "Where the paragraph comes from — a URL or citation. It is written "
                            "on the source anchor node this call creates (`source_anchor_id` in "
                            "the result), which every entity written here is one edge away from; "
                            "the chunk carries the call's `source_identifier`."
                        ),
                        "maxLength": _MESH_APPEND_MAX_ANCHOR_CHARS,
                    },
                },
                "required": ["text", "reading"],
                "additionalProperties": False,
            },
        },
    ]


# --------------------------------------------------------------------------
# Server build + transport
# --------------------------------------------------------------------------


def build_server(res: McpResources) -> Any:
    """Build the MCP ``Server`` with all Theogony tools registered.

    Returns an ``mcp.server.Server`` instance. The ``mcp`` SDK is
    imported lazily so the rest of theogony works without the optional
    ``mcp`` extra installed.
    """
    try:
        import mcp.types as types
        from mcp.server import Server
    except ImportError as exc:  # pragma: no cover - guard exercised only without extra
        raise RuntimeError(_INSTALL_HINT) from exc

    descriptors = _tool_descriptors()

    async def _list_tools(ctx: Any, params: Any) -> Any:
        return types.ListToolsResult(
            tools=[
                types.Tool(
                    name=d["name"],
                    description=d["description"],
                    input_schema=d["inputSchema"],
                )
                for d in descriptors
            ]
        )

    async def _dispatch(name: str, arguments: dict[str, Any]) -> Any:
        payload: Any
        if name == "pantheon_ask":
            raw_mode = arguments.get("pheromone_mode")
            mode_arg = None if raw_mode is None else str(raw_mode)
            raw_tm = arguments.get("thinking_max")
            tm_arg: int | None = None if raw_tm is None else int(raw_tm)
            payload = await tool_ask(
                res,
                q=arguments["q"],
                k=int(arguments.get("k", 10)),
                hops=int(arguments.get("hops", 2)),
                pheromone_mode=mode_arg,
                thinking_max=tm_arg,
                synthesize=bool(arguments.get("synthesize", True)),
            )
        elif name == "pantheon_node":
            payload = await tool_node(res, node_id=arguments["node_id"])
        elif name == "pantheon_status":
            payload = await tool_status(res)
        elif name == "pantheon_reports_list":
            payload = tool_reports_list(
                res,
                report_type=arguments.get("report_type", "") or "",
                last=int(arguments.get("last", 20)),
            )
        elif name == "pantheon_reports_show":
            payload = tool_reports_show(res, run_id=arguments["run_id"])
        elif name == "pantheon_chronicle_append":
            raw_frags = arguments.get("fragments", [])
            frags = raw_frags if isinstance(raw_frags, list) else []
            payload = await tool_chronicle_append(
                res,
                fragments=frags,
                context_note=arguments.get("context_note"),
            )
        elif name == "mesh_ask":
            payload = await tool_mesh_ask(
                res,
                q=arguments["q"],
                top_k=int(arguments.get("top_k", DEFAULT_TOP_K)),
                frame_profile=str(arguments.get("frame_profile", "any")),
                typed_only=bool(arguments.get("typed_only", True)),
            )
        elif name == "mesh_status":
            payload = tool_mesh_status(res)
        elif name == "mesh_append":
            raw_reading = arguments.get("reading")
            payload = await tool_mesh_append(
                res,
                text=str(arguments.get("text", "")),
                reading=raw_reading if isinstance(raw_reading, dict) else {},
                title=arguments.get("title"),
                anchor=arguments.get("anchor"),
            )
        else:
            raise ValueError(f"unknown tool: {name}")
        return payload

    async def _call_tool(ctx: Any, params: Any) -> Any:
        # The lowlevel Server no longer converts handler exceptions into a tool
        # error, so a raise here would reach the host as a protocol fault and
        # tell it nothing. Report the failure in the result instead.
        try:
            payload = await _dispatch(params.name, params.arguments or {})
        except Exception as exc:  # noqa: BLE001 - surfaced to the caller as a tool error
            return types.CallToolResult(
                content=[types.TextContent(type="text", text=str(exc))],
                is_error=True,
            )
        # A payload that carries `error` is a failed call, and a host can only
        # act on that if the result says so. Before PHX-1111 "no LLM key" came
        # back as a successful call whose body happened to contain an apology.
        failed = isinstance(payload, dict) and "error" in payload
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=json.dumps(payload, indent=2))],
            is_error=failed,
        )

    return Server(
        "theogony",
        on_list_tools=_list_tools,
        on_call_tool=_call_tool,
    )


@dataclass
class _SseHostingState:
    """Mutable process state for the HTTP/SSE MCP app."""

    resources: McpResources | None = None
    mcp_server: Any = None
    sse_transport: Any = None
    started_perf: float = 0.0
    last_query_at: datetime | None = None


@dataclass
class _IpRateBucket:
    hour_start: float
    hour_count: int
    day_start: float
    day_count: int


def _client_ip_from_scope(scope: dict[str, Any]) -> str:
    raw = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
    xff = raw.get("x-forwarded-for", "").strip()
    if xff:
        return xff.split(",")[0].strip() or "unknown"
    client = scope.get("client")
    if isinstance(client, tuple) and client and client[0]:
        return str(client[0])
    return "unknown"


class _HostedRateLimitMiddleware:
    """Per-IP rolling windows (hour + day) on /sse and /messages only."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self._buckets: dict[str, _IpRateBucket] = {}
        self._lock = asyncio.Lock()

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        if path == "/health" or not (path == "/sse" or path.startswith("/messages")):
            await self.app(scope, receive, send)
            return

        from starlette.requests import Request

        request = Request(scope, receive)
        state: _SseHostingState | None = getattr(request.app.state, "theogony_sse", None)
        if state is None or state.resources is None:
            await self.app(scope, receive, send)
            return
        settings = state.resources.settings
        hosted = settings.hosted
        if hosted.rate_limit_per_hour <= 0:
            await self.app(scope, receive, self._wrap_send_for_last_query(scope, state, send))
            return

        bypass = hosted.rate_limit_bypass_token
        if bypass is not None:
            hdr = request.headers.get("x-theogony-ratelimit-bypass", "")
            secret = bypass.get_secret_value()
            try:
                bypass_ok = bool(hdr) and hmac.compare_digest(hdr, secret)
            except (TypeError, ValueError):
                bypass_ok = False
            if bypass_ok:
                await self.app(scope, receive, self._wrap_send_for_last_query(scope, state, send))
                return

        ip = _client_ip_from_scope(scope)
        now = time.time()
        async with self._lock:
            b = self._buckets.get(ip)
            if b is None:
                b = _IpRateBucket(hour_start=now, hour_count=0, day_start=now, day_count=0)
                self._buckets[ip] = b
            if now - b.hour_start >= 3600.0:
                b.hour_start, b.hour_count = now, 0
            if now - b.day_start >= 86400.0:
                b.day_start, b.day_count = now, 0
            if (
                b.hour_count >= hosted.rate_limit_per_hour
                or b.day_count >= hosted.rate_limit_per_day
            ):
                from starlette.responses import JSONResponse

                reset_h = int(3600.0 - (now - b.hour_start))
                body = {
                    "error": "rate limit exceeded",
                    "limit_per_hour": hosted.rate_limit_per_hour,
                    "limit_per_day": hosted.rate_limit_per_day,
                    "retry_after_seconds": max(reset_h, 1),
                }
                resp = JSONResponse(body, status_code=429)
                await resp(scope, receive, send)
                return
            b.hour_count += 1
            b.day_count += 1

        await self.app(scope, receive, self._wrap_send_for_last_query(scope, state, send))

    def _wrap_send_for_last_query(
        self, scope: dict[str, Any], state: _SseHostingState, send: Any
    ) -> Any:
        method = scope.get("method", "")
        path = scope.get("path", "")

        async def wrapped(message: dict[str, Any]) -> None:
            if (
                message.get("type") == "http.response.start"
                and method == "POST"
                and path.startswith("/messages")
            ):
                status = message.get("status", 500)
                if isinstance(status, int) and status == 202:
                    state.last_query_at = datetime.now(UTC)
            await send(message)

        return wrapped


async def serve_stdio(*, seed_path: Path | None = None, mesh_root: Path | None = None) -> None:
    """Open resources, build the server, and run it over stdio.

    Used by ``theogony mcp`` and any other callsite that wants to host
    Pantheon over the MCP stdio transport. Requires the ``mcp`` extra;
    on its absence raises ``RuntimeError`` with an install hint.
    """
    try:
        from mcp.server.stdio import stdio_server
    except ImportError as exc:  # pragma: no cover - guard exercised only without extra
        raise RuntimeError(_INSTALL_HINT) from exc

    async with open_resources(seed_path=seed_path, mesh_root=mesh_root) as res:
        server = build_server(res)
        async with stdio_server() as (read_stream, write_stream):
            await server.run(
                read_stream,
                write_stream,
                server.create_initialization_options(),
            )


async def serve_sse(
    *, host: str, port: int, seed_path: Path | None, mesh_root: Path | None = None
) -> None:
    """Run the MCP server over HTTP + SSE (Starlette + uvicorn).

    Lazily imports ``mcp.server.sse``, Starlette, and uvicorn so the core
    package stays importable without the ``mcp`` extra.
    """
    try:
        import uvicorn
        from mcp.server.sse import SseServerTransport
        from starlette.applications import Starlette
        from starlette.requests import Request
        from starlette.responses import JSONResponse, Response
        from starlette.routing import Mount, Route
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(_INSTALL_HINT) from exc

    async def health(request: Request) -> JSONResponse:
        st: _SseHostingState = request.app.state.theogony_sse
        res = st.resources
        assert res is not None
        h = await res.store.health()
        backend = str(h.get("backend", "unknown"))
        store_label = "memory" if backend == "in_memory" else backend
        raw_nodes = h.get("nodes", 0)
        raw_edges = h.get("edges", 0)
        nodes = int(raw_nodes) if isinstance(raw_nodes, (int, float)) else 0
        edges = int(raw_edges) if isinstance(raw_edges, (int, float)) else 0
        uptime = time.perf_counter() - st.started_perf
        last_q = st.last_query_at
        last_s = None if last_q is None else last_q.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        payload = {
            "status": "ok",
            "version": __version__,
            "store": store_label,
            "embedding_model": f"{res.settings.embedding.model_id}@v1",
            "embedding_dim": res.settings.embedding.dim,
            "node_count": nodes,
            "edge_count": edges,
            "uptime_seconds": round(uptime, 1),
            "last_query_at": last_s,
        }
        return JSONResponse(payload)

    async def handle_sse(request: Request) -> Response:
        st: _SseHostingState = request.app.state.theogony_sse
        assert st.sse_transport is not None and st.mcp_server is not None
        async with st.sse_transport.connect_sse(
            request.scope,
            request.receive,
            request._send,  # noqa: SLF001
        ) as (read_stream, write_stream):
            await st.mcp_server.run(
                read_stream,
                write_stream,
                st.mcp_server.create_initialization_options(),
            )
        return Response()

    sse = SseServerTransport("/messages/")

    # Build the cockpit FastAPI sub-app (PHX-0074, W6) so the hosted
    # container can serve /cockpit alongside /sse + /messages/. The
    # cockpit and the MCP server share the SAME store + report_writer
    # + embedder + LLM — one set of resources, two surfaces.
    #
    # Construction here uses placeholder state; the lifespan below
    # populates the real resources before any request is served. This
    # split is necessary because Starlette routes (Mount) are immutable
    # after Starlette() is constructed, but our resources are loaded
    # inside the lifespan via open_resources().
    settings_preview = Settings()
    cockpit_subapp: FastAPI | None = None
    if settings_preview.cockpit.enabled:
        from fastapi import FastAPI as _FastAPI

        from theogony.cockpit import mount_cockpit

        cockpit_subapp = _FastAPI(title="Theogony Cockpit (mounted on MCP host)")
        cockpit_subapp.state.settings = settings_preview
        cockpit_subapp.state.audit = None
        cockpit_subapp.state.embedder = None
        cockpit_subapp.state.llm = None
        cockpit_subapp.state.store = None
        cockpit_subapp.state.report_writer = None
        cockpit_subapp.state.stub_detector = None
        cockpit_subapp.state.mnemosyne_classifier = None
        cockpit_subapp.state.oneiros = None
        cockpit_subapp.state.oneiros_task = None
        mount_cockpit(cockpit_subapp, settings_preview)

    @contextlib.asynccontextmanager
    async def sse_lifespan_outer(app: Starlette) -> AsyncIterator[None]:
        async with open_resources(seed_path=seed_path, mesh_root=mesh_root) as res:
            st = _SseHostingState()
            st.resources = res
            st.mcp_server = build_server(res)
            st.started_perf = time.perf_counter()
            st.last_query_at = None
            st.sse_transport = sse
            app.state.theogony_sse = st
            if cockpit_subapp is not None and res.settings.cockpit.enabled:
                from theogony.agents.mnemosyne_classifier import (
                    build_mnemosyne_classifier,
                )
                from theogony.curiosity.stub_detector import StubDetector

                cockpit_subapp.state.settings = res.settings
                cockpit_subapp.state.audit = res.audit
                cockpit_subapp.state.embedder = res.embedder
                cockpit_subapp.state.llm = res.llm
                cockpit_subapp.state.store = res.store
                cockpit_subapp.state.report_writer = res.report_writer
                cockpit_subapp.state.stub_detector = StubDetector(
                    res.settings.curiosity.stub_thresholds,
                )
                cockpit_subapp.state.mnemosyne_classifier = build_mnemosyne_classifier(
                    res.settings,
                    res.llm,
                )
                log.info("mcp sse: cockpit mounted at http://%s:%s/cockpit/", host, port)
            log.info("mcp sse: listening on http://%s:%s", host, port)
            yield

    routes = [
        Route("/health", endpoint=health, methods=["GET"]),
        Route("/sse", endpoint=handle_sse, methods=["GET"]),
        Mount("/messages/", app=sse.handle_post_message),
    ]
    if cockpit_subapp is not None:
        # Mount at root (empty prefix) — the cockpit's APIRouter already
        # carries prefix="/cockpit", so Starlette must NOT strip a prefix
        # before forwarding. /health, /sse, /messages/ are matched first
        # (Starlette tries routes in order); the cockpit catches the
        # rest, which in practice only includes /cockpit/* and the
        # static-asset paths it owns.
        routes.append(Mount("/", app=cockpit_subapp))

    from starlette.middleware import Middleware

    app = Starlette(
        routes=routes,
        lifespan=sse_lifespan_outer,
        middleware=[Middleware(_HostedRateLimitMiddleware)],
    )

    config = uvicorn.Config(app, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()


__all__ = [
    "McpResources",
    "build_server",
    "open_resources",
    "serve_sse",
    "serve_stdio",
    "tool_ask",
    "tool_mesh_append",
    "tool_mesh_ask",
    "tool_mesh_status",
    "tool_node",
    "tool_reports_list",
    "tool_reports_show",
    "tool_status",
]
