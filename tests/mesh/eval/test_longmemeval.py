"""LongMemEval as dated paragraphs (PHX-1152).

The sessions here are invented; the release is not in the repository. Pinned is
what a wrong adapter would hide: the order of the sessions, the date in what
both the reader and the passages arm see, the numbering the source index
relies on, and an answer key that accepts what the release says it accepts.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from theogony.mesh.eval import longmemeval as lme
from theogony.mesh.eval.qa_answers import best_over_golds
from theogony.mesh.eval.qa_mesh import (
    ingest_cached_readings,
    paragraph_of,
    prompt_sha256,
    reading_key,
    unit_rows,
)
from theogony.mesh.ingestion.kadmos_v2 import _split_paragraphs
from theogony.mesh.runtime.oneiros_tick import MeshRuntime


def _turn(role: str, content: str, *, marked: bool = False) -> dict[str, Any]:
    return {"role": role, "content": content, **({"has_answer": True} if marked else {})}


def _row(**overrides: Any) -> dict[str, Any]:
    """Two statements of one fact and a filler, in the release's wrong order."""
    row: dict[str, Any] = {
        "question_id": "q1",
        "question_type": "knowledge-update",
        "question": "How many bikes do I own?",
        "answer": 4,
        "question_date": "2023/06/06 (Tue) 10:00",
        "haystack_session_ids": ["later", "filler", "earlier"],
        "haystack_dates": [
            "2023/05/27 (Sat) 10:20",
            "2023/05/26 (Fri) 08:00",
            "2023/05/25 (Thu) 20:21",
        ],
        "haystack_sessions": [
            [_turn("user", "I bought a Brompton, so I own four bikes.", marked=True)],
            [
                _turn("user", "Suggest a pasta.\n\nSomething quick."),
                _turn("assistant", "Try carbonara."),
            ],
            [
                _turn("user", "I own three bikes.", marked=True),
                _turn("assistant", "Three bikes is plenty."),
            ],
        ],
        "answer_session_ids": ["earlier", "later"],
    }
    return row | overrides


def test_sessions_are_read_in_the_order_of_their_dates() -> None:
    history = lme.history_question(_row())
    assert history.sessions == ["earlier", "filler", "later"]
    assert history.evidence == {"earlier": {0}, "later": {2}}
    assert history.question.gold_idxs == {0, 2}


def test_a_paragraph_carries_its_date_and_only_the_users_words() -> None:
    history = lme.history_question(_row())
    assert history.passages[0].text == (
        "On 2023-05-25 (Thursday) at 20:21, the user said: I own three bikes."
    )
    assert not any("carbonara" in p.text or "plenty" in p.text for p in history.passages)


def test_the_same_session_on_two_dates_is_two_readings() -> None:
    turns = [_turn("user", "Suggest a pasta.")]
    texts = [
        lme.session_paragraphs(turns, lme.session_time(stamp))[0][0]
        for stamp in ("2023/05/25 (Thu) 20:21", "2023/05/26 (Fri) 20:21")
    ]
    assert reading_key(texts[0]) != reading_key(texts[1])


def test_the_reader_splits_a_history_into_exactly_its_passages() -> None:
    """A blank line inside a turn would shift every later paragraph number, and
    the sources arm would lay other sessions beneath the entities."""
    paragraphs = [paragraph_of(p) for p in lme.history_question(_row()).passages]
    assert _split_paragraphs("\n\n".join(paragraphs)) == paragraphs


@pytest.mark.parametrize(
    "text",
    ["One sentence here. " * 40, "word " * 150, "x" * 700, "line\n" * 150],
    ids=["sentences", "words", "one long word", "lines"],
)
def test_a_long_session_is_cut_and_nothing_is_lost(text: str) -> None:
    turns = [_turn("user", "Short."), _turn("user", text, marked=True)]
    parts = lme.session_paragraphs(turns, lme.session_time("2023/05/25 (Thu) 20:21"), max_chars=200)
    bodies = [t.split("the user said: ", 1)[1] for t, _ in parts]
    assert len(parts) > 1 and max(map(len, bodies)) <= 200
    assert "".join("".join(bodies).split()) == "".join(f"Short.{text}".split())
    assert f"part 2 of {len(parts)}, the user said:" in parts[1][0]
    assert parts[-1][1]


@pytest.mark.parametrize(
    ("question", "answer", "reply"),
    [
        ("How many bikes do I own?", 4, "four"),
        ("How many sessions did I attend?", "five", "5"),
        ("How long did it take?", "nine months", "9 months"),
        (
            "How many days ago did I meet Emma?",
            "9 days ago. 10 days (including the last day) is also acceptable.",
            "10",
        ),
        ("What was my best time?", "25 minutes and 50 seconds (or 25:50)", "25:50"),
        (
            "How long had I had the rug?",
            "One week. Answers ranging from 7 days to 10 days are also acceptable.",
            "8 days",
        ),
        ("How many festivals did I attend?", "I attended four movie festivals.", "4"),
        ("Do I have other bikes?", "Yes. (You have a road bike too.)", "Yes"),
    ],
)
def test_the_key_accepts_what_the_release_says_it_accepts(
    question: str, answer: object, reply: str
) -> None:
    assert best_over_golds(reply, lme.gold_forms(question, answer))[0] == 1.0


@pytest.mark.parametrize(
    ("question", "answer", "reply"),
    [
        ("How many bikes do I own?", 4, "3"),
        # Two numbers asked, two answered: one of them alone is not the answer.
        (
            "How many engineers did I lead at first? How many do I lead now?",
            "You led 4 engineers. Now, you lead 5 engineers",
            "4",
        ),
        ("How many weeks in total?", "2 weeks for one, 4 weeks for the other, so 6.", "2"),
    ],
)
def test_the_key_does_not_accept_a_part_or_the_old_value(
    question: str, answer: object, reply: str
) -> None:
    assert best_over_golds(reply, lme.gold_forms(question, answer))[0] == 0.0


def test_the_date_of_the_question_adds_no_name_to_look_up() -> None:
    history = lme.history_question(_row())
    assert history.bare_question == "How many bikes do I own?"
    assert history.question.question == f"(today is tuesday, 2023-06-06) {history.bare_question}"


def test_the_ceiling_wants_every_evidence_session() -> None:
    history = lme.history_question(_row())
    assert history.evidence_held([0, 2])
    assert not history.evidence_held([0, 1])
    # "4" stands in no paragraph as a span worth matching; "in a shed" would.
    assert not history.gold_is_span
    spoken = [[_turn("user", "I keep it in a shed.", marked=True)], [], []]
    assert lme.history_question(_row(answer="in a shed", haystack_sessions=spoken)).gold_is_span


def test_an_unanswerable_question_has_no_evidence_and_is_scored_by_declining() -> None:
    row = _row(question_id="q1_abs", answer="The information provided is not enough.")
    for session in row["haystack_sessions"]:
        for turn in session:
            turn.pop("has_answer", None)
    history = lme.history_question(row)
    assert history.unanswerable and not history.evidence_held(range(3))
    assert lme.declined("UNKNOWN.") and not lme.declined("four, unknown to me")


def test_a_release_file_with_another_hash_is_refused(tmp_path: Path) -> None:
    rows = [_row(), _row(question_id="q2", question_type="single-session-user")]
    named = tmp_path / "longmemeval_s_cleaned.json"
    named.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(ValueError, match="not the pinned release"):
        lme.load_histories(named)
    sample = tmp_path / "sample.json"
    sample.write_text(json.dumps(rows), encoding="utf-8")
    assert [h.question.qid for h in lme.load_histories(sample)] == ["q1"]
    with pytest.raises(FileNotFoundError, match="huggingface.co"):
        lme.load_histories(tmp_path / "absent.json")


def _reading(count: str) -> dict[str, Any]:
    return {
        "concepts": [
            {"label": "the user", "description": f"Owns {count} bikes."},
            {"label": "Brompton", "description": f"One of the user's {count} bikes."},
        ],
        "relations": [{"source": "the user", "target": "Brompton", "relation_descriptor": "owns"}],
        "paragraph_concept": None,
    }


def test_the_shipped_reader_and_harness_take_a_history_as_it_is(tmp_path: Path) -> None:
    """Read, retrieved and asked with no model: every arm the ticket registers."""
    row = _row(question="How many bikes, the Brompton included?")
    for session in row["haystack_sessions"]:
        if not any(turn.get("has_answer") for turn in session):
            session.append(_turn("user", "I went for a walk by the river again. " * 40))
    history = lme.history_question(row)
    texts = [p.text for p in history.passages]
    readings = {reading_key(texts[0]): _reading("three"), reading_key(texts[2]): _reading("four")}
    runtime = MeshRuntime(tmp_path / "mesh", semantic_dim=8, frame_dim=8)
    report = asyncio.run(ingest_cached_readings(runtime, history.passages, readings))
    assert (report.paragraphs, report.hits, report.misses) == (3, 2, 1)

    vectors = unit_rows(np.eye(3, 8, dtype=np.float32) + 0.1)
    jobs = lme.history_jobs(history, runtime, vectors, [1.0] + [0.0] * 7)
    by_arm = {j.result.arm: j for j in jobs}
    assert list(by_arm) == [
        "closed_book",
        lme.TYPED_ARM,
        lme.SOURCES_ARM,
        "passages_long_yn@typed",
        "passages_long_yn@sources",
        lme.HISTORY_ARM,
    ]
    assert "the user owns Brompton" in by_arm[lme.SOURCES_ARM].prompt
    assert "2023-05-27 (Saturday)" in by_arm[lme.SOURCES_ARM].prompt
    assert all(j.system.endswith(lme.DECLINE) for j in jobs)
    assert all(j.result.prompt_sha256 == prompt_sha256(j.system, j.prompt) for j in jobs)
    for mesh_arm, passages_arm in lme.PASSAGES_AT.items():
        assert len(by_arm[passages_arm].prompt) >= len(by_arm[mesh_arm].prompt)
    whole = by_arm[lme.HISTORY_ARM]
    assert [whole.prompt.index(t) for t in texts] == sorted(whole.prompt.index(t) for t in texts)
    # The ceiling reads what stands in the prompt: the typed arm shows no
    # paragraph, the sources arm the two whose readings the mesh holds.
    shown = {arm: lme.shown_passages(history, job) for arm, job in by_arm.items()}
    assert shown[lme.TYPED_ARM] == [] and shown[lme.HISTORY_ARM] == [0, 1, 2]
    assert shown[lme.SOURCES_ARM] == [0, 2] and history.evidence_held(shown[lme.SOURCES_ARM])


def test_a_history_too_short_to_match_is_refused_not_reported_as_equal(tmp_path: Path) -> None:
    history = lme.history_question(_row(question="How many bikes, the Brompton included?"))
    readings = {reading_key(p.text): _reading("many " * 200) for p in history.passages}
    runtime = MeshRuntime(tmp_path / "mesh", semantic_dim=8, frame_dim=8)
    asyncio.run(ingest_cached_readings(runtime, history.passages, readings))
    with pytest.raises(ValueError, match="no number of paragraphs"):
        lme.history_jobs(history, runtime, unit_rows(np.eye(3, 8) + 0.1), [1.0] + [0.0] * 7)
