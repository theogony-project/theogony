"""Typer surface for ``theogony mesh`` (Step S1 + S2)."""

from __future__ import annotations

import asyncio
import json
import shutil
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from theogony.agents.factory import build_llm_from_settings, build_named_llm
from theogony.config.settings import Settings
from theogony.mesh import frames
from theogony.mesh.ingestion.kadmos_v2 import MeshParagraphReader
from theogony.mesh.ingestion.replay import (
    load_readings,
    load_readings_meta,
    paragraphs_of,
    replay_text,
)
from theogony.mesh.retrieval import RetrievalResult, retrieve
from theogony.mesh.retrieval.constellation import constellation_verdict
from theogony.mesh.retrieval.defaults import DEFAULT_K_SEEDS, DEFAULT_TOP_K
from theogony.mesh.runtime.oneiros_tick import (
    DEFAULT_RENORM_SCALE,
    MeshRuntime,
    mesh_workspace_exists,
)
from theogony.mesh.seeds.wikidata5m import (
    Wikidata5mSeedImporter,
    build_default_embedder,
    build_embedder,
)
from theogony.mesh.seeds.wikidata5m.embedder import EdgesOnlyEmbedder, MeshEmbedder
from theogony.mesh.storage.edges import DEFAULT_MAX_OUT_DEGREE
from theogony.reporting.models import MeshQueryRunReport, MeshTickReport
from theogony.reporting.writer import RunReportWriter
from theogony.seeds import DEMO_CORPUS, demo_corpus_path, demo_readings_path

mesh_app = typer.Typer(
    name="mesh",
    no_args_is_help=True,
    help="MESH substrate commands (Step S1 — parallel to legacy path).",
)
seed_app = typer.Typer(
    name="seed",
    no_args_is_help=True,
    help="Bootstrap seed pipelines for the MESH substrate.",
)
_console = Console()

_MESH_ROOT_HELP = "Mesh workspace directory (defaults to {data_dir}/mesh from settings)."
MESH_ROOT = typer.Option(None, "--root", help=_MESH_ROOT_HELP)
QID_FILE = typer.Option(
    None,
    "--qid-file",
    help=(
        "Seed only Q-IDs listed in this file (one per line; optional degree column). "
        "Overrides --max-entities file-order selection."
    ),
)
DATA_ROOT = typer.Option(
    None,
    "--data-root",
    help=(
        "Path containing wikidata5m_entity.txt, wikidata5m_text.txt, "
        "wikidata5m_relation.txt, and wikidata5m_all_triplet.txt."
    ),
)


def _default_root(settings: Settings) -> Path:
    return (settings.data_dir / "mesh").resolve()


def _default_seed_data_root(settings: Settings) -> Path:
    return (settings.data_dir / "raw" / "wikidata5m").resolve()


@mesh_app.command("status")
def mesh_status(
    mesh_root: Path | None = MESH_ROOT,
) -> None:
    """Print node/edge counts, current Lance version, and last tick timestamp."""
    settings = Settings()
    root = mesh_root.resolve() if mesh_root is not None else _default_root(settings)
    rt = MeshRuntime.open(root)
    summary = {
        "mesh_root": str(root),
        "chunk_nodes": rt.nodes.chunk_count(),
        "consolidated_nodes": rt.nodes.consolidated_count(),
        "mesh_edges": rt.edges.count_rows(),
        "delta_buffer_pending": rt.edges.delta.pending(),
        "lance_version": rt.current_lance_version(),
        "last_tick_at": str(rt.last_tick_at()),
        "lance_uri": str(root / "lance"),
    }
    _console.print(Panel.fit(json.dumps(summary, indent=2), title="mesh status"))


@mesh_app.command("ingest")
def mesh_ingest(
    source: str = typer.Argument(..., help="Project Gutenberg book id or local text file path."),
    paragraphs: int = typer.Option(
        0,
        "--paragraphs",
        "-p",
        help="Number of paragraphs to read (0 = all).",
    ),
    text_file: bool = typer.Option(
        False,
        "--text-file",
        help="Treat source as a local text file path instead of a Gutenberg id.",
    ),
    source_type: str = typer.Option(
        "text",
        "--source-type",
        help="Source type label used when ingesting a local text file.",
    ),
    title: str | None = typer.Option(
        None,
        "--title",
        help="Override title for local text ingestion.",
    ),
    anchor: str | None = typer.Option(
        None,
        "--anchor",
        help="Override anchor for local text ingestion.",
    ),
    structural_neighbours: int = typer.Option(
        12,
        "--structural-neighbours",
        help=(
            "PHX-1049: cap `shares_entities_with` partners kept per paragraph. "
            "0 restores the uncapped all-pairs lattice (the A/B control arm)."
        ),
    ),
    spend_limit_usd: float | None = typer.Option(
        None,
        "--spend-limit-usd",
        help=(
            "PHX-1126: read with the provider the settings name and only that one, "
            "ask the account first, and stop at this many USD. Without it the read "
            "keeps the configured fallback and has no limit."
        ),
    ),
    accrue_descriptions: bool = typer.Option(
        True,
        "--accrue-descriptions/--no-accrue-descriptions",
        help=(
            "PHX-1119: fold a later mention's description into the node it names, "
            "with both PHX-1121 guards. --no-accrue-descriptions builds the write path "
            "before PHX-1119 (the off arm of PHX-1118's measurement)."
        ),
    ),
    mesh_root: Path | None = MESH_ROOT,
) -> None:
    """Read a source into the MESH substrate with dense paragraph topology.

    The reader calls the language model the settings name, once per paragraph.
    By default it keeps the configured fallback and runs without a spend limit:
    this is a user's own read with their own key, not a measurement whose
    results are attributed to one model, and the default provider (OpenAI)
    cannot price a call's worst case, which a limit needs (PHX-1124).
    `--spend-limit-usd` puts it behind the limit, with the named provider only
    and a preflight before the first call; a stop ends the read with its reason
    and the reader's failure report (PHX-1126).
    """
    settings = Settings()
    root = mesh_root.resolve() if mesh_root is not None else _default_root(settings)
    rt = MeshRuntime.open(root)
    limited = None
    if spend_limit_usd is not None:
        try:
            limited = build_named_llm(settings, spend_limit_usd=spend_limit_usd)
        except ValueError as exc:
            _console.print(Panel.fit(Text(str(exc)), title="mesh ingest", style="red"))
            raise typer.Exit(code=1) from exc
    llm = limited if limited is not None else build_llm_from_settings(settings)
    reader = MeshParagraphReader(
        rt,
        llm=llm,
        max_paragraphs=paragraphs if paragraphs > 0 else 0,
        settings=settings,
        max_structural_neighbours=structural_neighbours,
        accrue_descriptions=accrue_descriptions,
    )

    if text_file:
        path = Path(source).resolve()
        raw_text = path.read_text(encoding="utf-8")
        # The anchor is what every source-anchor node will *say about its own
        # provenance*, forever. An absolute path says where the file happened to
        # sit during one run, which is not the same thing and does not survive a
        # copy: the founding mesh was read from a working copy — correctly — and
        # all 1,219 of its anchors ended up reading
        # "(/private/tmp/claude-501/.../scratchpad/...)" (PHX-1084).
        #
        # Falling back to the bare filename keeps that from recurring. It is still
        # a weak identifier, so say so rather than let it pass silently: `--anchor`
        # takes a URL or a citation and is what this wants.
        derived_anchor = anchor or path.name
        if anchor is None:
            _console.print(
                f"[yellow]note[/yellow] no --anchor given; source anchors will read "
                f"{derived_anchor!r}. Pass --anchor with a URL or citation for "
                f"provenance that survives moving the file."
            )
    try:
        if text_file:
            result = asyncio.run(
                reader.read_text(
                    text=raw_text,
                    source_type=source_type,
                    source_identifier=str(path),
                    title=title or path.stem,
                    anchor=derived_anchor,
                )
            )
        else:
            result = asyncio.run(reader.read_book(source))
    except Exception as exc:
        # The reader has written what it could and a report that says so
        # (PHX-1116); point at it rather than end on a traceback. A book whose
        # download failed never reached the reader and has no report.
        failed = reader.failure_report
        if failed is not None and reader.failure_report_path is not None:
            where = f"\nreport: {failed.run_id} (status failed)"
        elif failed is not None:
            where = f"\nits failure report could not be written: {reader.failure_report_error}"
        else:
            where = ""
        # Text, not markup: an exception's "[...]" would be read as a style tag.
        _console.print(
            Panel.fit(Text(f"read failed: {exc}{where}"), title="mesh ingest", style="red")
        )
        if limited is not None:
            _console.print(f"[dim]spend: {limited.summary()}[/dim]")
        raise typer.Exit(code=1) from exc

    _console.print(Panel.fit(json.dumps(result, indent=2), title="mesh ingest result"))
    if limited is not None:
        _console.print(f"[dim]spend: {limited.summary()}[/dim]")


# What the demo's reader did with a re-mention: since PHX-1119 it accrues the
# description, from a mention that names its node, identity vector kept.
DEMO_ACCRUAL = "names, identity kept (PHX-1119)"


@mesh_app.command("demo")
def mesh_demo(
    paragraphs: int = typer.Option(
        0, "--paragraphs", "-p", help="Paragraphs to replay (0 = the whole corpus, 95)."
    ),
    replace: bool = typer.Option(
        False,
        "--replace",
        help=(
            "Delete whatever workspace is at the root first. Without it the command "
            "refuses to touch a workspace that is not the demo."
        ),
    ),
    mesh_root: Path | None = MESH_ROOT,
) -> None:
    """Build a real mesh with no API key: Hesiod's Theogony, from bundled Kadmos readings.

    The readings were recorded once with a live language model
    (scripts/record_demo_readings.py); here they are replayed through the
    shipped reader — the same linker, identity resolution, typed edges and
    frames a live read produces — into the default workspace, where
    `theogony mesh ask` and `theogony mcp` (mesh_ask) find it. About a minute.
    """
    settings = Settings()
    root = mesh_root.resolve() if mesh_root is not None else _default_root(settings)

    text = demo_corpus_path().read_text(encoding="utf-8")
    readings = load_readings(demo_readings_path())
    meta = load_readings_meta(demo_readings_path())
    total = len(paragraphs_of(text))
    planned = len(paragraphs_of(text, max_paragraphs=paragraphs)) if paragraphs > 0 else total

    if mesh_workspace_exists(root):
        existing = MeshRuntime.open(root)
        state = existing.state()
        nodes, edges = existing.nodes.consolidated_count(), existing.edges.count_rows()
        is_demo = state.get("demo_corpus") == DEMO_CORPUS.slug
        built = int(state.get("demo_paragraphs") or 0)
        # A demo built before PHX-1119 has the same nodes and edges and no accrued
        # descriptions; it is ours to rebuild, not "already here".
        current = state.get("demo_accrual") == DEMO_ACCRUAL
        if is_demo and not current and not replace:
            _console.print(
                "[dim]The demo here was built before description accrual became the "
                "default (PHX-1119); rebuilding it.[/dim]"
            )
        if is_demo and current and not replace and built >= planned:
            _console.print(
                Panel.fit(
                    f"The demo mesh is already here: {root}\n"
                    f"{nodes} nodes, {edges} edges, {built} of {total} paragraphs.\n\n"
                    f'[dim]Ask it:[/dim]  theogony mesh ask "Who are the children of Cronos?"\n'
                    "[dim]Serve it:[/dim] theogony mcp   [dim](mesh_ask, mesh_status)[/dim]\n"
                    "[dim]Rebuild:[/dim]  theogony mesh demo --replace",
                    title="theogony mesh demo",
                    border_style="green",
                )
            )
            return
        # Ours to replace: the demo itself (asked for again, or for more of the
        # corpus than it holds), or an initialised workspace with no rows — what
        # `mesh status` or `mesh ask` leave behind at an untouched default root.
        # Anything with content that is not the demo is somebody's, and stays.
        empty = nodes == 0 and edges == 0 and existing.nodes.chunk_count() == 0
        if not (is_demo or replace or empty):
            _console.print(
                Panel.fit(
                    f"[red]A workspace is already at[/red] {root}\n"
                    f"{nodes} nodes, {edges} edges — and it is not the demo.\n\n"
                    "[dim]Pass --root for another directory, or --replace to delete this "
                    "workspace and build the demo in its place.[/dim]",
                    title="theogony mesh demo",
                    border_style="red",
                )
            )
            raise typer.Exit(code=1)
        del existing
        shutil.rmtree(root)

    # The configured embedder's dimension, so the vectoriser uses that model
    # and `theogony mcp` can query the workspace with the same one.
    rt = MeshRuntime(root, semantic_dim=settings.embedding.dim, frame_dim=frames.DEFAULT_FRAME_DIM)
    _console.print(
        f"[dim]{DEMO_CORPUS.title}: replaying {planned} of {total} recorded paragraphs "
        f"into {root} (embedder {settings.embedding.model_id})[/dim]"
    )
    started = time.perf_counter()

    def progress(n: int) -> None:
        if n % 10 == 0 or n == planned:
            elapsed = time.perf_counter() - started
            _console.print(
                f"[dim]  {n:3d}/{planned}  {elapsed:5.1f} s  {elapsed / n:.2f} s/paragraph[/dim]"
            )

    def abandon() -> None:
        # This command created the directory a moment ago; a half-built mesh
        # left behind would be refused as "not the demo" on the next run and
        # served by `theogony mcp` as if it were one.
        del rt.nodes, rt.edges, rt.audit
        shutil.rmtree(root, ignore_errors=True)

    try:
        result = asyncio.run(
            replay_text(
                rt,
                text,
                readings,
                source_type=DEMO_CORPUS.source_type,
                source_identifier=DEMO_CORPUS.source_identifier,
                title=DEMO_CORPUS.title,
                anchor=DEMO_CORPUS.anchor,
                max_paragraphs=paragraphs if paragraphs > 0 else 0,
                compact_every=50,
                on_call=progress,
                settings=settings,
            )
        )
        rt.compact()
    except BaseException:
        abandon()
        raise
    elapsed = time.perf_counter() - started
    nodes, edges = rt.nodes.consolidated_count(), rt.edges.count_rows()
    summary = (
        f"{DEMO_CORPUS.title}\n"
        f"{result.paragraphs} paragraphs replayed ({result.hits} readings, "
        f"{result.misses} missing) in {elapsed:.0f} s — {nodes} nodes, {edges} edges, "
        f"{result.report.get('relations', '?')} typed relations.\n"
        f"Workspace: {root}\n\n"
        f'[dim]Ask it:[/dim]  theogony mesh ask "Who are the children of Cronos?"\n'
        "[dim]Serve it:[/dim] theogony mcp   [dim]-> mesh_ask, mesh_status; no API key[/dim]\n"
        f"[dim]Source:[/dim]  {DEMO_CORPUS.anchor} — {DEMO_CORPUS.provenance}"
    )
    if result.misses:
        abandon()
        _console.print(
            Panel.fit(
                f"[red]{result.misses} paragraph(s) had no recorded reading; the workspace "
                "was not kept.[/red]\n"
                "[dim]The bundled readings should cover every paragraph of the bundled text — "
                "this is a defect worth a ticket.[/dim]\n\n" + summary,
                title="theogony mesh demo — incomplete",
                border_style="red",
            )
        )
        raise typer.Exit(code=1)
    # Marked only now: a workspace carries this marker only when every
    # paragraph was read, so "already here" is never said of a holed build.
    rt.update_state(
        {
            "demo_corpus": DEMO_CORPUS.slug,
            "demo_built_at": datetime.now(UTC).isoformat(),
            "demo_paragraphs": result.paragraphs,
            "demo_readings_recorded_at": meta.get("recorded_at"),
            "demo_readings_model_ids": meta.get("model_ids"),
            "demo_accrual": DEMO_ACCRUAL,
        }
    )
    _console.print(Panel.fit(summary, title="theogony mesh demo", border_style="green"))


@mesh_app.command("tick")
def mesh_tick(
    decay_lambda: float = typer.Option(
        0.05,
        "--decay-lambda",
        help=(
            "Super-linear decay rate (0 = no forgetting). Applied to every edge that did "
            "NOT fire since the last tick; see --no-decay-gate."
        ),
    ),
    decay_gate: bool = typer.Option(
        True,
        "--decay-gate/--no-decay-gate",
        help=(
            "Spare edges that fired since the last tick from decay (MESH_SUBSTRATE §2: "
            "'edges that are not fired weaken'). Measured as the one knob under which a "
            "used edge holds (PHX-1102)."
        ),
    ),
    renormalise: str = typer.Option(
        "global",
        "--renormalise",
        help=(
            "Homeostatic renormalisation after decay (MESH_SUBSTRATE §6): global (one "
            "factor over all edges; the set point is anchored at first use) | out | in "
            "(each node's outgoing / incoming total held) | off. Measured as the one "
            "reading that stops use from crowding out the rest (PHX-1106)."
        ),
    ),
    renorm_scale: float = typer.Option(
        DEFAULT_RENORM_SCALE,
        "--renorm-scale",
        help=(
            "Set point as a fraction of the weight per node the mesh carries when "
            "renormalisation is first switched on; only read when no set point is "
            "stored yet. 0.9 keeps the ingested weight distinctions where 1.0 flattens "
            "them (PHX-1106)."
        ),
    ),
    dt: float = typer.Option(
        1.0,
        "--dt",
        help="Time delta multiplied into the decay step.",
    ),
    max_out_degree: int = typer.Option(
        DEFAULT_MAX_OUT_DEGREE,
        "--max-out-degree",
        help=(
            "Saturation cap: keep only the strongest N outbound edges per node. "
            "Defaults to the doctrine's lowest tier cap (MESH_SUBSTRATE §3)."
        ),
    ),
    w_max: float = typer.Option(
        1.0,
        "--w-max",
        help="Weight ceiling for Hebbian delta merges and saturation.",
    ),
    keep_versions_hours: float = typer.Option(
        0.0,
        "--keep-versions-hours",
        help=(
            "Hours of Lance version snapshots to retain. These are one-per-write "
            "storage snapshots, not the substrate's record — that is the audit log "
            "— and keeping them makes every later append markedly slower "
            "(PHX-1060). Raise this to keep them anyway."
        ),
    ),
    mesh_root: Path | None = MESH_ROOT,
) -> None:
    """Run one minimal Oneiros tick over the workspace.

    Drains the Hebbian delta buffer, merges deltas, applies super-linear decay,
    enforces saturation caps, rewrites the edge table, and commits a Lance
    version. This is the substrate's write-side dynamics driver — the loop that
    lets the Chronik consolidate strong co-activations and forget unused edges
    "without reading new text". Emits a MeshTickReport.
    """
    settings = Settings()
    root = mesh_root.resolve() if mesh_root is not None else _default_root(settings)
    rt = MeshRuntime.open(root)

    started_at = datetime.now(UTC)
    try:
        result = rt.run_minimal_tick(
            lam=decay_lambda,
            dt=dt,
            max_out_degree=max_out_degree,
            w_max=w_max,
            version_retention=timedelta(hours=keep_versions_hours),
            decay_gate=decay_gate,
            renormalise=None if renormalise == "off" else renormalise,
            renorm_scale=renorm_scale,
        )
    except Exception as exc:
        # `verdict="good"` used to be written unconditionally, below, after a call
        # that had no error path at all — so a tick that died mid-rewrite left no
        # report whatsoever, and the substrate's own record showed nothing had
        # happened (PHX-1082).
        failed_at = datetime.now(UTC)
        RunReportWriter(settings.run_reports_dir).write(
            MeshTickReport(
                started_at=started_at,
                finished_at=failed_at,
                duration_s=(failed_at - started_at).total_seconds(),
                status="failed",
                verdict="poor",
                verdict_reasoning=f"tick raised {type(exc).__name__}: {exc}",
                edges_before=0,
                edges_after=0,
                delta_drained=0,
                decay_lambda=decay_lambda,
                dt=dt,
                max_out_degree=max_out_degree,
                w_max=w_max,
            )
        )
        _console.print(Panel.fit(f"tick failed: {exc}", title="mesh tick", style="red"))
        raise typer.Exit(code=1) from exc
    finished_at = datetime.now(UTC)

    report = MeshTickReport(
        started_at=started_at,
        finished_at=finished_at,
        duration_s=(finished_at - started_at).total_seconds(),
        status="completed",
        verdict="good",
        verdict_reasoning=(
            f"drained {result.delta_drained} delta(s); "
            f"edges {result.edges_before} -> {result.edges_after}"
        ),
        edges_before=result.edges_before,
        edges_after=result.edges_after,
        delta_drained=result.delta_drained,
        decay_lambda=decay_lambda,
        dt=dt,
        max_out_degree=max_out_degree,
        w_max=w_max,
        audit_id=result.audit_id,
        new_lance_version=result.new_lance_version,
    )
    RunReportWriter(settings.run_reports_dir).write(report)

    summary = {
        "mesh_root": str(root),
        "edges_before": result.edges_before,
        "edges_after": result.edges_after,
        "delta_drained": result.delta_drained,
        "decay_lambda": decay_lambda,
        "max_out_degree": max_out_degree,
        "audit_id": result.audit_id,
        "new_lance_version": result.new_lance_version,
        "versions_pruned": sum(result.versions_pruned.values()),
        "pids_backfilled": result.pids_backfilled,
        "run_report": report.run_id,
    }
    _console.print(Panel.fit(json.dumps(summary, indent=2), title="mesh tick"))


@seed_app.command("wikidata5m")
def mesh_seed_wikidata5m(
    max_entities: int = typer.Option(
        0,
        "--max-entities",
        help="Cap streamed entity/text pairs (0 = all).",
    ),
    max_triplets: int = typer.Option(
        0,
        "--max-triplets",
        help="Cap streamed triplets (0 = all).",
    ),
    qid_file: Path | None = QID_FILE,
    batch_size: int = typer.Option(
        8,
        "--batch-size",
        help="Embedding batch size (lower = less peak RAM on Apple Silicon).",
    ),
    max_embedding_chars: int = typer.Option(
        2048,
        "--max-embedding-chars",
        help="Clip wikipedia paragraphs before embedding (raw text is not stored on mesh).",
    ),
    embedder_name: str | None = typer.Option(
        None,
        "--embedder",
        help="Embedder id: bge-m3 or bge-small-en. Default = auto-select.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Parse and report without writing nodes, edges, or audit rows.",
    ),
    edges_only: bool = typer.Option(
        False,
        "--edges-only",
        help="Skip entity embedding; append edges to an existing seeded workspace.",
    ),
    mesh_root: Path | None = MESH_ROOT,
    data_root: Path | None = DATA_ROOT,
) -> None:
    """Seed the mesh from the wikidata5m KEPLER dataset."""
    settings = Settings()
    root = mesh_root.resolve() if mesh_root is not None else _default_root(settings)
    resolved_data_root = (
        data_root.resolve() if data_root is not None else _default_seed_data_root(settings)
    )

    async def _run() -> dict[str, object]:
        embedder: MeshEmbedder
        if edges_only:
            runtime = MeshRuntime.open(root)
            requested_name = "edges-only"
            embedder = EdgesOnlyEmbedder(runtime.semantic_dim)
        else:
            if embedder_name is None:
                requested_name, embedder = await build_default_embedder()
            else:
                requested_name = embedder_name
                embedder = build_embedder(embedder_name)
                await embedder.embed_many(["mesh seed smoke probe"], batch_size=1)

            runtime = MeshRuntime.open(root, semantic_dim=embedder.dim, frame_dim=64)
            if runtime.semantic_dim != embedder.dim:
                raise ValueError(
                    f"mesh workspace uses semantic_dim={runtime.semantic_dim}, "
                    f"but embedder {embedder.model_id} produces dim={embedder.dim}"
                )

        importer = Wikidata5mSeedImporter(
            runtime,
            data_root=resolved_data_root,
            embedder=embedder,
            embedder_requested=requested_name,
            batch_size=batch_size,
            max_embedding_chars=max_embedding_chars,
            report_writer=RunReportWriter(settings.run_reports_dir),
        )
        return await importer.run(
            max_entities=max_entities,
            max_triplets=max_triplets,
            qid_file=qid_file.resolve() if qid_file is not None else None,
            edges_only=edges_only,
            dry_run=dry_run,
        )

    result = asyncio.run(_run())
    _console.print(Panel.fit(json.dumps(result, indent=2), title="mesh seed wikidata5m"))


async def _query_embedder(target_dim: int, requested: str | None) -> MeshEmbedder:
    """Pick an embedder whose dimension matches the workspace's semantic_dim."""
    names = [requested] if requested else ["bge-m3", "bge-small-en"]
    for name in names:
        embedder = build_embedder(name)
        await embedder.embed_many(["mesh ask probe"], batch_size=1)
        if embedder.dim == target_dim:
            return embedder
        if requested is not None:
            raise ValueError(
                f"embedder {embedder.model_id} produces dim={embedder.dim}, "
                f"but mesh workspace uses semantic_dim={target_dim}"
            )
    raise ValueError(
        f"no known embedder matches workspace semantic_dim={target_dim}; pass --embedder explicitly"
    )


def _mesh_query_verdict(
    result: RetrievalResult,
) -> tuple[Literal["good", "partial", "poor"], str]:
    return constellation_verdict(result.constellation)


def _render_constellation(result: RetrievalResult, *, max_nodes: int = 20) -> None:
    c = result.constellation
    node_table = Table(title="Constellation — activated nodes", show_lines=False)
    node_table.add_column("#", justify="right", style="dim")
    node_table.add_column("name", overflow="fold")
    node_table.add_column("qid", style="cyan")
    node_table.add_column("tier", justify="right")
    node_table.add_column("activation", justify="right")
    node_table.add_column("flags")
    for i, node in enumerate(c.nodes[:max_nodes], start=1):
        flags = []
        if node.is_seed:
            flags.append("seed")
        if node.is_source_anchor:
            flags.append("src")
        if node.is_candidate:
            flags.append("cand")
        node_table.add_row(
            str(i),
            node.name,
            node.qid or "-",
            str(node.tier),
            f"{node.activation:.4f}",
            ",".join(flags) or "-",
        )
    _console.print(node_table)

    if c.edges:
        edge_table = Table(title="Constellation — edges in working set")
        edge_table.add_column("source", overflow="fold")
        edge_table.add_column("relation", style="magenta")
        edge_table.add_column("target", overflow="fold")
        edge_table.add_column("weight", justify="right")
        for edge in c.edges[:max_nodes]:
            edge_table.add_row(
                edge.source_name,
                edge.relation_descriptor or "~",
                edge.target_name,
                f"{edge.weight:.3f}",
            )
        _console.print(edge_table)

    summary = {
        "operator": c.operator,
        "frame_routed": c.frame_routed,
        "seeds": len(c.seed_node_ids),
        "nodes": len(c.nodes),
        "edges": len(c.edges),
        "source_anchors": len(c.source_anchor_ids),
        "gaps": c.gaps,
        "hebbian_deltas": result.hebbian_deltas,
        "timings_ms": {k: round(v, 1) for k, v in result.timings_ms.items()},
    }
    _console.print(Panel.fit(json.dumps(summary, indent=2), title="mesh ask summary"))


@mesh_app.command("ask")
def mesh_ask(
    query: str = typer.Argument(
        ..., help="Natural-language query (embedded, then SA over the mesh)."
    ),
    operator: str = typer.Option(
        "ppr", "--operator", help="Propagation operator: ppr | degnorm | raw."
    ),
    top_k: int = typer.Option(
        DEFAULT_TOP_K, "--top-k", help="Max nodes in the returned Constellation."
    ),
    k_seeds: int = typer.Option(
        DEFAULT_K_SEEDS, "--seeds", help="Diversified seed count (MMR + weight-class)."
    ),
    hops: int = typer.Option(3, "--hops", help="Hops for raw/degnorm operators."),
    ann_limit: int = typer.Option(64, "--ann-limit", help="Vector-search candidates before MMR."),
    degree_beta: float = typer.Option(
        0.0,
        "--degree-beta",
        help="PHX-1042: divide incoming activation by in_degree**beta each hop (0 = off).",
    ),
    hub_mask_top_n: int = typer.Option(
        0,
        "--hub-mask-top-n",
        help="PHX-1042: zero the top-N in-degree hubs before assembly (0 = off; seeds survive).",
    ),
    embedder_name: str | None = typer.Option(
        None, "--embedder", help="bge-m3 | bge-small-en (default: match workspace dim)."
    ),
    vector_column: str = typer.Option(
        "semantic_vector",
        "--vector-column",
        help="ANN column: semantic_vector | description_vector.",
    ),
    frame_profile: str = typer.Option(
        "any",
        "--frame-profile",
        help=(
            "Epistemic frame to route on (MESH_RETRIEVAL §'Frame-sensitive resonance'): "
            "any (no routing) | what_is | what_was_believed | evidence | contradiction. "
            "`contradiction` attenuates every settled claim and admits the disputed, "
            "superseded and refuted — the query Argus needs (PHX-1107). Routing was "
            "unreachable outside tests until this flag existed (PHX-1095)."
        ),
    ),
    frame_threshold: float = typer.Option(
        0.0,
        "--frame-threshold",
        help="Zero edges whose endpoint frame consistency falls below this (0 = soft scaling).",
    ),
    json_out: bool = typer.Option(
        False, "--json", help="Emit the Constellation as JSON instead of tables."
    ),
    hebbian: bool = typer.Option(
        False,
        "--hebbian",
        help=(
            "Reinforce the traversed edges into the delta buffer (off by default: a "
            "query that mutates the mesh would make evaluations non-reproducible). "
            "Deltas are applied by the next `theogony mesh tick`."
        ),
    ),
    hebbian_learning_rate: float = typer.Option(
        0.01, "--hebbian-lr", help="Weight credited per unit of endpoint co-activation."
    ),
    mesh_root: Path | None = MESH_ROOT,
) -> None:
    """Query the MESH substrate: embed -> diversified injection -> Spreading Activation."""
    settings = Settings()
    root = mesh_root.resolve() if mesh_root is not None else _default_root(settings)
    rt = MeshRuntime.open(root)
    started_at = datetime.now(UTC)

    async def _embed() -> tuple[str, list[float], int]:
        embedder = await _query_embedder(rt.semantic_dim, embedder_name)
        t = time.perf_counter()
        vector = (await embedder.embed_many([query], batch_size=1))[0]
        return embedder.model_id, vector, int((time.perf_counter() - t) * 1000.0)

    model_id, query_vector, embed_ms = asyncio.run(_embed())

    # `any` is the neutral (zero) frame, which `retrieve` treats as no routing
    # at all, so the default path is byte-for-byte what it was before the flag.
    requested_frame = frames.query_frame(frame_profile, dim=rt.frame_dim)
    active_frame = requested_frame if any(abs(v) > 0.0 for v in requested_frame) else None

    result = retrieve(
        rt,
        query_vector,
        operator=operator,
        top_k=top_k,
        k_seeds=k_seeds,
        hops=hops,
        ann_limit=ann_limit,
        degree_beta=degree_beta,
        hub_mask_top_n=hub_mask_top_n,
        vector_column=vector_column,
        query=query,
        query_frame=active_frame,
        frame_threshold=frame_threshold,
        hebbian=hebbian,
        hebbian_learning_rate=hebbian_learning_rate,
    )
    finished_at = datetime.now(UTC)
    verdict, reasoning = _mesh_query_verdict(result)
    c = result.constellation
    report = MeshQueryRunReport(
        started_at=started_at,
        finished_at=finished_at,
        duration_s=(finished_at - started_at).total_seconds(),
        status="completed",
        verdict=verdict,
        verdict_reasoning=f"{reasoning} (embedder={model_id})",
        query=query,
        query_length_chars=len(query),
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
    RunReportWriter(settings.run_reports_dir).write(report)

    if json_out:
        _console.print_json(c.model_dump_json())
    else:
        _render_constellation(result)


mesh_app.add_typer(seed_app, name="seed")
