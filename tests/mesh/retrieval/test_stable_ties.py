"""PHX-1141: entities of equal activation keep one order at every depth.

`torch.topk` returns ties in an order that depends on k, so the first 50
entities of a 200-deep Constellation were not always the 50 of a 50-deep one.
On the measured meshes ties are the norm: a stable sort left only 16 of 150
HotpotQA and 7 of 150 2Wiki typed renderings as they were. `stable_ties`
orders them by CSR position instead.
"""

from __future__ import annotations

import argparse
import importlib.util
import inspect
import sys
from datetime import UTC, datetime
from pathlib import Path

import torch
from ulid import ULID

from theogony.mesh.retrieval.constellation import assemble_constellation, top_activations
from theogony.mesh.retrieval.defaults import DEFAULT_STABLE_TIES
from theogony.mesh.retrieval.retrieve import retrieve
from theogony.mesh.runtime.oneiros_tick import MeshRuntime
from theogony.mesh.schemas import ConsolidatedNode, Edge

_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "mesh_qa_constellation.py"


def _chain(runtime: MeshRuntime, n: int) -> None:
    now = datetime.now(UTC)
    nodes = [
        ConsolidatedNode(
            id=ULID(),
            born_at=now,
            last_fired_at=now,
            semantic_vector=[0.1] * runtime.semantic_dim,
            frame_vector=[0.0] * runtime.frame_dim,
            description=f"Entity {i}",
            description_vector=[0.1] * runtime.semantic_dim,
            tags=["entity"],
        )
        for i in range(n)
    ]
    runtime.nodes.append_consolidated_many(nodes)
    ids = [str(node.id) for node in nodes]
    runtime.edges.append_edges(
        [
            Edge(
                source_id=ids[i],
                target_id=ids[i + 1],
                weight=1.0,
                born_at=now,
                last_fired_at=now,
                relation_kind="semantic",
                relation_descriptor="next",
                creation_context="test",
            )
            for i in range(n - 1)
        ]
    )
    runtime.invalidate_csr_cache()


def _tied_activation(n: int) -> torch.Tensor:
    # Three activation levels, every level shared by many nodes: the shape the
    # measured meshes give, where ties are the rule.
    return torch.tensor([float(3 - (i % 3)) for i in range(n)])


def _content_ids(result: object) -> list[str]:
    return [node.node_id for node in result.nodes]  # type: ignore[attr-defined]


def test_ties_keep_csr_order(mesh_runtime: MeshRuntime) -> None:
    _chain(mesh_runtime, 60)
    csr = mesh_runtime.rebuild_csr()
    activation = _tied_activation(len(csr.node_ids))

    result = assemble_constellation(mesh_runtime, activation, csr, top_k=12, stable_ties=True)

    got = _content_ids(result)
    expected = [
        csr.node_ids[i]
        for i in sorted(range(len(csr.node_ids)), key=lambda i: (-float(activation[i]), i))
    ][:12]
    assert got == expected


def test_a_shallow_constellation_is_a_prefix_of_a_deep_one(mesh_runtime: MeshRuntime) -> None:
    _chain(mesh_runtime, 60)
    csr = mesh_runtime.rebuild_csr()
    activation = _tied_activation(len(csr.node_ids))

    shallow = assemble_constellation(mesh_runtime, activation, csr, top_k=10, stable_ties=True)
    deep = assemble_constellation(mesh_runtime, activation, csr, top_k=40, stable_ties=True)

    assert _content_ids(deep)[:10] == _content_ids(shallow)
    expected = [
        csr.node_ids[i]
        for i in sorted(range(len(csr.node_ids)), key=lambda i: (-float(activation[i]), i))
    ]
    assert _content_ids(shallow) == expected[:10]


def test_the_order_does_not_depend_on_k_at_mesh_scale() -> None:
    """At a few thousand tied nodes `torch.topk` reorders ties with k; the
    stable order must not."""
    activation = _tied_activation(3000)
    _, shallow = top_activations(activation, 26, stable_ties=True)
    _, deep = top_activations(activation, 216, stable_ties=True)
    assert deep[:26].tolist() == shallow.tolist()
    expected = sorted(range(3000), key=lambda i: (-float(activation[i]), i))[:26]
    assert shallow.tolist() == expected


def test_the_linear_form_equals_a_full_stable_sort() -> None:
    torch.manual_seed(0)
    for n, k in ((3000, 66), (500, 1), (40, 40), (1000, 216)):
        activation = torch.randint(0, 5, (n,)).float()  # heavy ties, one straddling the cut
        values, indices = top_activations(activation, k, stable_ties=True)
        full_values, full_indices = torch.sort(activation, descending=True, stable=True)
        assert indices.tolist() == full_indices[:k].tolist()
        assert values.tolist() == full_values[:k].tolist()


def test_the_default_path_is_topk() -> None:
    activation = torch.tensor([0.5, 2.0, 1.0, 3.0])
    values, indices = top_activations(activation, 2)
    expected_values, expected_indices = torch.topk(activation, 2)
    assert values.tolist() == expected_values.tolist()
    assert indices.tolist() == expected_indices.tolist()


def test_the_option_reaches_assembly_through_retrieve() -> None:
    assert DEFAULT_STABLE_TIES is False, "PHX-1141: off until measured in answers"
    assert inspect.signature(retrieve).parameters["stable_ties"].default is DEFAULT_STABLE_TIES
    assert (
        inspect.signature(assemble_constellation).parameters["stable_ties"].default
        is DEFAULT_STABLE_TIES
    )
    source = inspect.getsource(retrieve)
    assert "stable_ties=stable_ties" in source


def _harness() -> object:
    spec = importlib.util.spec_from_file_location("mesh_qa_constellation_phx1141", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["mesh_qa_constellation_phx1141"] = module
    spec.loader.exec_module(module)
    return module


def test_sizes_only_and_answers_pass_the_same_retrieval_options() -> None:
    """The reviewers of PHX-1140 found --sizes-only building its options from
    --seeds alone, so a no-call count of the wide anchors measured the narrow
    ones under the wide anchors' flags."""
    harness = _harness()
    args = argparse.Namespace(
        seeds=8,
        name_anchor_span=6,
        name_anchor_unicode=True,
        name_anchor_raw_spans=True,
        stable_ties=True,
    )
    assert harness._retrieve_kwargs(args) == {  # type: ignore[attr-defined]
        "k_seeds": 8,
        "name_anchor_max_span": 6,
        "name_anchor_unicode": True,
        "name_anchor_raw_spans": True,
        "stable_ties": True,
    }
    source = _SCRIPT.read_text(encoding="utf-8")
    assert source.count("retrieve_kwargs = _retrieve_kwargs(args)") == 2
    none = argparse.Namespace(
        seeds=None,
        name_anchor_span=None,
        name_anchor_unicode=None,
        name_anchor_raw_spans=None,
        stable_ties=None,
    )
    assert harness._retrieve_kwargs(none) == {}  # type: ignore[attr-defined]
    # --no-stable-ties keeps torch.topk's order reachable after a default flip,
    # and the run records the order it used, not the flag it was given.
    off = argparse.Namespace(
        seeds=None,
        name_anchor_span=None,
        name_anchor_unicode=None,
        name_anchor_raw_spans=None,
        stable_ties=False,
    )
    assert harness._retrieve_kwargs(off) == {"stable_ties": False}  # type: ignore[attr-defined]
    assert harness._stable_ties(none) is DEFAULT_STABLE_TIES  # type: ignore[attr-defined]
    assert harness._stable_ties(off) is False  # type: ignore[attr-defined]
    # The --sizes-only report, the run file and, since PHX-1150, the header of
    # the prompts --export-jobs hands a reader outside the project.
    assert source.count('"stable_ties": _stable_ties(args),') == 3


def test_a_run_records_the_name_anchors_it_used() -> None:
    """PHX-1147 made the wide anchors the default, so an unset flag no longer
    means the narrow ones. A run records what it used, and the narrow anchors
    stay reachable with explicit flags."""
    harness = _harness()
    unset = argparse.Namespace(
        seeds=None,
        name_anchor_span=None,
        name_anchor_unicode=None,
        name_anchor_raw_spans=None,
        stable_ties=None,
    )
    assert harness._name_anchors(unset) == {  # type: ignore[attr-defined]
        "name_anchor_span": 14,
        "name_anchor_unicode": True,
        "name_anchor_raw_spans": True,
    }
    narrow = argparse.Namespace(
        seeds=None,
        name_anchor_span=3,
        name_anchor_unicode=False,
        name_anchor_raw_spans=False,
        stable_ties=None,
    )
    assert harness._retrieve_kwargs(narrow) == {  # type: ignore[attr-defined]
        "name_anchor_max_span": 3,
        "name_anchor_unicode": False,
        "name_anchor_raw_spans": False,
    }
    assert harness._name_anchors(narrow) == {  # type: ignore[attr-defined]
        "name_anchor_span": 3,
        "name_anchor_unicode": False,
        "name_anchor_raw_spans": False,
    }
