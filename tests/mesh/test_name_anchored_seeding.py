"""Retrieval seeds on the entities a question names, not only on what it resembles.

Vector search finds nodes that look like the *question*. The answer to a question
usually does not look like it: "What children did Themis bear to Zeus?" is
answered by Eunomia, Dike and Eirene, which rank 2345, 2578 and 2764 by cosine
because they share nothing with the words of the question — they are related to
something *in* it.

Measured on the founding gold set, every expected entity sits exactly one hop
from an entity the question names, against a 6.6% chance baseline. Looking those
up by name in the index the substrate already maintains took recall from 48% to
65%, and questions answered in full from 13 of 32 to 18 (PHX-1068).
"""

from __future__ import annotations

from datetime import UTC, datetime

from ulid import ULID

from theogony.mesh.retrieval.retrieve import _name_anchor_seeds
from theogony.mesh.runtime.oneiros_tick import MeshRuntime
from theogony.mesh.schemas import ConsolidatedNode, Edge


def _node(runtime: MeshRuntime, description: str, tags: list[str], *, anchor: bool = False) -> str:
    now = datetime.now(UTC)
    node = ConsolidatedNode(
        id=ULID(),
        born_at=now,
        last_fired_at=now,
        semantic_vector=[0.1] * runtime.semantic_dim,
        frame_vector=[0.0] * runtime.frame_dim,
        description=description,
        description_vector=[0.1] * runtime.semantic_dim,
        tags=tags,
        is_source_anchor=anchor,
    )
    runtime.nodes.append_consolidated(node)
    return str(node.id)


def _csr(runtime: MeshRuntime, ids: list[str]):
    now = datetime.now(UTC)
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
            for i in range(len(ids) - 1)
        ]
    )
    runtime.invalidate_csr_cache()
    return runtime.rebuild_csr()


def test_an_entity_named_in_the_question_becomes_a_seed(mesh_runtime: MeshRuntime) -> None:
    zeus = _node(mesh_runtime, "Zeus — King of the gods", ["Zeus"])
    other = _node(mesh_runtime, "Eunomia — Order", ["Eunomia"])
    csr = _csr(mesh_runtime, [zeus, other])

    seeds = _name_anchor_seeds(mesh_runtime, "What did Zeus decree?", csr)

    assert csr.id_to_index[zeus] in seeds
    assert seeds[csr.id_to_index[zeus]] == 1.0, "an exact name match beats any cosine"


def test_question_words_are_not_looked_up_as_names(mesh_runtime: MeshRuntime) -> None:
    """ "Who" and "What" are capitalised because they open a sentence."""
    who = _node(mesh_runtime, "Who — a node that should never be seeded this way", ["Who"])
    what = _node(mesh_runtime, "What — likewise", ["What"])
    csr = _csr(mesh_runtime, [who, what])

    seeds = _name_anchor_seeds(mesh_runtime, "Who did what?", csr)

    assert seeds == {}


def test_a_query_naming_nothing_seeds_nothing(mesh_runtime: MeshRuntime) -> None:
    a = _node(mesh_runtime, "Zeus — King of the gods", ["Zeus"])
    b = _node(mesh_runtime, "Hera — Queen of the gods", ["Hera"])
    csr = _csr(mesh_runtime, [a, b])

    assert _name_anchor_seeds(mesh_runtime, "what happened next", csr) == {}
    assert _name_anchor_seeds(mesh_runtime, "", csr) == {}


def test_multi_word_names_are_found(mesh_runtime: MeshRuntime) -> None:
    strait = _node(mesh_runtime, "The Straits of Messina — a narrow strait", ["Straits of Messina"])
    other = _node(mesh_runtime, "Zeus — King of the gods", ["Zeus"])
    csr = _csr(mesh_runtime, [strait, other])

    seeds = _name_anchor_seeds(mesh_runtime, "Where are the Straits of Messina?", csr)

    assert csr.id_to_index[strait] in seeds


def test_source_anchors_are_never_seeded_by_name(mesh_runtime: MeshRuntime) -> None:
    """Anchors are provenance. Seeding them would flood the answer with apparatus."""
    anchor = _node(mesh_runtime, "Theogony — text paragraph", ["Theogony"], anchor=True)
    entity = _node(mesh_runtime, "Zeus — King of the gods", ["Zeus"])
    csr = _csr(mesh_runtime, [anchor, entity])

    seeds = _name_anchor_seeds(mesh_runtime, "What does the Theogony say?", csr)

    assert csr.id_to_index[anchor] not in seeds


def test_the_anchor_count_is_capped(mesh_runtime: MeshRuntime) -> None:
    """A long question must not drown the ANN's contribution in name seeds."""
    ids = [_node(mesh_runtime, f"Name{i} — an entity", [f"Name{i}"]) for i in range(12)]
    csr = _csr(mesh_runtime, ids)

    question = "Tell me about " + " and ".join(f"Name{i}" for i in range(12))
    seeds = _name_anchor_seeds(mesh_runtime, question, csr, max_anchors=4)

    assert len(seeds) <= 4


def test_a_broad_category_word_does_not_starve_the_entity(mesh_runtime: MeshRuntime) -> None:
    """The subject of the question must survive a category prefix.

    Anchor spans were served in generation order — longest n-gram first — and the
    first one took the whole budget. On the founding mesh `greek mythology`
    matches 18 nodes, so "In Greek mythology, who is the father of Zeus?" spent
    all eight slots on paragraph summaries and never looked `Zeus` up at all.
    Two differently-worded questions returned the identical eight anchors, none
    of them the subject (PHX-1081).

    A fanout cut-off was measured and rejected: across the 47 gold questions the
    widest real name is `Hermes` at 11 nodes and the narrowest category word is
    `mythology` at 15. Ordering by fanout needs no such line.
    """
    # The filler is written FIRST on purpose. The label index returns rows in
    # insertion order, so writing Zeus first would put him inside the category's
    # own first page and the test would pass against the defect it exists for.
    filler = [
        _node(mesh_runtime, f"A paragraph about myth {i}", ["greek mythology"]) for i in range(20)
    ]
    zeus = _node(mesh_runtime, "Zeus — king of the gods", ["zeus", "greek mythology"])
    ids = [zeus, *filler]
    csr = _csr(mesh_runtime, ids)

    plain = _name_anchor_seeds(mesh_runtime, "Who is the father of Zeus?", csr)
    prefixed = _name_anchor_seeds(
        mesh_runtime, "In Greek mythology, who is the father of Zeus?", csr
    )

    zeus_index = csr.id_to_index[zeus]
    assert zeus_index in plain, "sanity: the plain question must find Zeus"
    assert zeus_index in prefixed, "the category prefix must not evict the subject"


def test_the_named_subject_is_seeded_before_the_category(mesh_runtime: MeshRuntime) -> None:
    """Narrow span first — that ordering IS the fix.

    Not "the two questions get different anchors": both subjects here carry the
    category tag themselves, so the category span legitimately pulls both in
    either question. What must hold is precedence. Under generation order the
    category ran first and the budget was gone before the subject was read.
    """
    filler = [
        _node(mesh_runtime, f"A paragraph about myth {i}", ["greek mythology"]) for i in range(20)
    ]
    zeus = _node(mesh_runtime, "Zeus — king of the gods", ["zeus", "greek mythology"])
    cronus = _node(mesh_runtime, "Cronus — the titan", ["cronus", "greek mythology"])
    csr = _csr(mesh_runtime, [*filler, zeus, cronus])

    for question, subject in (
        ("In Greek mythology, who fathered Zeus?", zeus),
        ("In Greek mythology, who was Cronus?", cronus),
    ):
        seeds = _name_anchor_seeds(mesh_runtime, question, csr)
        assert list(seeds)[0] == csr.id_to_index[subject], (
            f"{question!r}: the subject must be the first anchor, not the category"
        )


def test_a_narrow_name_still_gets_the_whole_budget_when_nothing_competes(
    mesh_runtime: MeshRuntime,
) -> None:
    """The fix must not cap the good case to rescue the bad one.

    A per-span quota was tried first and rejected for exactly this: it took "Who
    is the father of Zeus?" from six anchors to three, because Zeus legitimately
    answers to six nodes on the founding mesh.
    """
    ids = [_node(mesh_runtime, f"Zeus, aspect {i}", ["zeus"]) for i in range(6)]
    csr = _csr(mesh_runtime, ids)
    seeds = _name_anchor_seeds(mesh_runtime, "Who is the father of Zeus?", csr)
    assert len(seeds) == 6, "one name answering to six nodes must seed all six"


def test_raw_spans_fold_punctuation_as_the_label_index_does(mesh_runtime: MeshRuntime) -> None:
    """PHX-1145: the label index stores "O.K. Connery" as `ok connery` and "To
    Mary – with Love" with a double space where the dash was. Joined tokens ask
    `o k connery` and `to mary with love`, so neither was ever found; the span
    as the question wrote it is folded the same way as the label."""
    film = _node(mesh_runtime, "O.K. Connery — a 1967 Eurospy comedy", ["O.K. Connery"])
    drama = _node(mesh_runtime, "To Mary – with Love — a 1936 drama", ["To Mary – with Love"])
    other = _node(mesh_runtime, "The Bag Man — a 1985 film", ["The Bag Man"])
    csr = _csr(mesh_runtime, [film, drama, other])
    question = "Which film came out first, O.K. Connery or To Mary – With Love?"

    joined = _name_anchor_seeds(
        mesh_runtime, question, csr, max_span=6, unicode_tokens=True, raw_spans=False
    )
    raw = _name_anchor_seeds(
        mesh_runtime, question, csr, max_span=6, unicode_tokens=True, raw_spans=True
    )

    assert csr.id_to_index[film] not in joined
    assert csr.id_to_index[drama] not in joined
    assert csr.id_to_index[film] in raw
    assert csr.id_to_index[drama] in raw


def test_raw_spans_still_find_plain_names(mesh_runtime: MeshRuntime) -> None:
    strait = _node(mesh_runtime, "The Straits of Messina — a narrow strait", ["Straits of Messina"])
    other = _node(mesh_runtime, "Zeus — King of the gods", ["Zeus"])
    csr = _csr(mesh_runtime, [strait, other])

    seeds = _name_anchor_seeds(
        mesh_runtime, "Did Zeus sail the Straits of Messina?", csr, raw_spans=True
    )

    assert csr.id_to_index[strait] in seeds
    assert csr.id_to_index[other] in seeds


def test_raw_spans_reach_retrieve_and_the_harness() -> None:
    import inspect
    from pathlib import Path

    from theogony.mesh.retrieval.retrieve import retrieve

    # On by default since PHX-1147.
    assert inspect.signature(retrieve).parameters["name_anchor_raw_spans"].default is True
    assert "raw_spans=name_anchor_raw_spans" in inspect.getsource(retrieve)
    script = Path(__file__).resolve().parents[2] / "scripts" / "mesh_qa_constellation.py"
    source = script.read_text(encoding="utf-8")
    assert '"--name-anchor-raw-spans"' in source
    assert 'kwargs["name_anchor_raw_spans"] = args.name_anchor_raw_spans' in source
    # Two run files, the lengths file and, since PHX-1150, the header of the prompts
    # --export-jobs hands a reader outside the project.
    assert source.count("**_name_anchors(args),") == 4


def test_raw_spans_keep_digits_and_one_space(mesh_runtime: MeshRuntime) -> None:
    """Joined tokens skip the digits between words, so a name with a number in
    it was asked without it; the raw span keeps it, and a doubled space in the
    question is asked as one."""
    trophy = _node(
        mesh_runtime,
        "The 2000 ICC KnockOut Trophy — a cricket tournament",
        ["The 2000 ICC KnockOut Trophy"],
    )
    other = _node(mesh_runtime, "Zeus — King of the gods", ["Zeus"])
    csr = _csr(mesh_runtime, [trophy, other])
    question = "Who won The 2000 ICC  KnockOut Trophy?"

    joined = _name_anchor_seeds(mesh_runtime, question, csr, max_span=6, raw_spans=False)
    raw = _name_anchor_seeds(mesh_runtime, question, csr, max_span=6, raw_spans=True)

    assert csr.id_to_index[trophy] not in joined
    assert csr.id_to_index[trophy] in raw


def test_the_label_fold_cuts_letters_outside_a_z_on_both_sides() -> None:
    """PHX-1148: the index fold keeps a-z only, so a span and a label of
    different names meet on what is left of them; the letter-keeping fold
    tells them apart, and agrees with the index fold on text in a-z."""
    from theogony.mesh.storage.nodes import _normalize_label, fold_label_letters, hit_names_span

    assert _normalize_label("Dụ") == _normalize_label("Łódź") == "d"
    assert fold_label_letters("Dụ") == "du"
    assert fold_label_letters("Łódź") == "łodz"
    assert fold_label_letters("Åland") == "aland"
    for plain in ("O.K. Connery", "Zeus's Thunderbolt", "The 2000 ICC KnockOut Trophy"):
        assert fold_label_letters(plain) == _normalize_label(plain)

    assert not hit_names_span(["Łódź — a city in Poland", "Łódź"], "Dụ")
    assert not hit_names_span(["Åland", "Åland Islands"], "Land")
    assert hit_names_span(["Béla Bartók — a composer", "Béla Bartók"], "Béla Bartók")
    assert hit_names_span(["Zeus — King of the gods", "Zeus"], "Zeus")
    # The okina is a spacing modifier letter: the index fold removes it, and so
    # does this one, so a name written with and without it stays one name.
    assert fold_label_letters("Hawaiʻi") == "hawaii"
    assert hit_names_span(
        ["Hawaiʻi Institute of Marine Biology"], "Hawaii Institute of Marine Biology"
    )
    assert hit_names_span(["Hawaii"], "Hawaiʻi")
    assert not hit_names_span(["Brighamia insignis", "ʻŌlulu"], "Lulu")


def test_the_fold_check_drops_hits_of_another_name(mesh_runtime: MeshRuntime) -> None:
    """ "Dụ" is looked up as `d`, the key "Łódź" is stored under, and "Land" as
    `land`, the key "Åland" is stored under; without the check both hits become
    seeds beside the node that carries the name. With the check both are
    dropped, and that node stays."""
    lodz = _node(mesh_runtime, "Łódź — a city in Poland", ["Łódź"])
    tu_du = _node(mesh_runtime, "Từ Dụ — an empress dowager", ["Từ Dụ"])
    aland = _node(mesh_runtime, "Åland — an autonomous region", ["Åland"])
    csr = _csr(mesh_runtime, [lodz, tu_du, aland])
    question = "Who is the father-in-law of Từ Dụ, who never saw TV Land?"

    unchecked = _name_anchor_seeds(mesh_runtime, question, csr)
    checked = _name_anchor_seeds(mesh_runtime, question, csr, fold_check=True)

    assert csr.id_to_index[lodz] in unchecked
    assert csr.id_to_index[aland] in unchecked
    assert csr.id_to_index[tu_du] in unchecked
    assert csr.id_to_index[lodz] not in checked
    assert csr.id_to_index[aland] not in checked
    assert csr.id_to_index[tu_du] in checked


def test_the_fold_check_keeps_names_the_fold_cuts_alike(mesh_runtime: MeshRuntime) -> None:
    """Most spans the fold cuts find the node that carries the same name, cut
    the same way: those hits stay."""
    bartok = _node(mesh_runtime, "Béla Bartók — a Hungarian composer", ["Béla Bartók"])
    other = _node(mesh_runtime, "Zeus — King of the gods", ["Zeus"])
    csr = _csr(mesh_runtime, [bartok, other])

    seeds = _name_anchor_seeds(
        mesh_runtime, "Did Béla Bartók write about Zeus?", csr, fold_check=True
    )

    assert csr.id_to_index[bartok] in seeds
    assert csr.id_to_index[other] in seeds


def test_the_fold_check_gives_the_seat_back(mesh_runtime: MeshRuntime) -> None:
    """A wrong hit on a one-node key sorts before a right name that two nodes
    carry and takes the only seat; with the check the seat goes to the name."""
    lodz = _node(mesh_runtime, "Łódź — a city in Poland", ["Łódź"])
    tu_du = _node(mesh_runtime, "Từ Dụ — an empress dowager", ["Từ Dụ"])
    tomb = _node(mesh_runtime, "Từ Dụ — a tomb", ["Từ Dụ"])
    csr = _csr(mesh_runtime, [lodz, tu_du, tomb])
    question = "Who is the father-in-law of Từ Dụ?"

    unchecked = _name_anchor_seeds(mesh_runtime, question, csr, max_anchors=1)
    checked = _name_anchor_seeds(mesh_runtime, question, csr, max_anchors=1, fold_check=True)

    assert set(unchecked) == {csr.id_to_index[lodz]}
    assert checked
    assert set(checked) <= {csr.id_to_index[tu_du], csr.id_to_index[tomb]}
