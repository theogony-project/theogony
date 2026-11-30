"""PHX-1144: unseen questions drawn from a release, in the layout load_dataset reads.

The HippoRAG_v2 files hold exactly the 1,000 questions every measurement read,
so PHX-1143's "fresh sample" was the same sample. The draw must refuse a release
that does not contain the excluded questions, never return one of them, and
write files the benchmark loader reads unchanged.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from theogony.mesh.eval.qa_datasets import load_dataset

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "qa_fresh_questions.py"
_spec = importlib.util.spec_from_file_location("qa_fresh_questions", _SCRIPT)
assert _spec is not None and _spec.loader is not None
fresh = importlib.util.module_from_spec(_spec)
sys.modules["qa_fresh_questions"] = fresh
_spec.loader.exec_module(fresh)


def _row(i: int, *, columnar: bool = False) -> dict:
    titles = [f"Film {i}", f"Director {i}", f"Other {i}"]
    sentences = [
        [f"Film {i} is a film.", "It came out in 1990."],
        [f"Director {i} was born."],
        ["Noise."],
    ]
    context: object = (
        {"title": titles, "sentences": sentences}
        if columnar
        else [[t, s] for t, s in zip(titles, sentences, strict=True)]
    )
    facts: object = (
        {"title": [titles[0], titles[1]], "sent_id": [1, 0]}
        if columnar
        else [[titles[0], 1], [titles[1], 0]]
    )
    return {
        "_id": f"q{i:03d}",
        "type": "comparison" if i % 2 else "compositional",
        "question": f"When did Film {i} come out?",
        "answer": "1990",
        "context": context,
        "supporting_facts": facts,
    }


def test_the_draw_never_returns_an_excluded_question() -> None:
    release = [_row(i) for i in range(40)]
    excluded = release[:30]
    drawn = fresh.draw(release, excluded, n=8, seed=1144)
    assert len(drawn) == 8
    assert not {r["_id"] for r in drawn} & {r["_id"] for r in excluded}
    assert drawn == fresh.draw(list(reversed(release)), excluded, n=8, seed=1144)


def test_a_release_missing_an_excluded_question_is_refused() -> None:
    release = [_row(i) for i in range(10)]
    with pytest.raises(SystemExit, match="not in the release"):
        fresh.draw(release, [_row(99)], n=2, seed=0)


def test_the_same_question_under_another_id_is_excluded_too() -> None:
    release = [_row(i) for i in range(5)]
    twin = dict(_row(0), _id="other-id")
    drawn = fresh.draw(release + [twin], [release[0]], n=4, seed=0)
    assert all(r["question"] != release[0]["question"] for r in drawn)


def test_columnar_rows_come_out_in_the_list_layout() -> None:
    row = fresh.normalised(_row(3, columnar=True))
    assert row["context"][0] == ["Film 3", ["Film 3 is a film.", "It came out in 1990."]]
    assert row["supporting_facts"] == [["Film 3", 1], ["Director 3", 0]]


def test_the_written_files_load_as_a_benchmark(tmp_path: Path) -> None:
    release = [_row(i) for i in range(20)]
    drawn = fresh.draw(release, release[:10], n=6, seed=7)
    corpus = fresh.corpus_of(drawn, fresh.JOIN["2wikimultihopqa"])
    (tmp_path / "2wikimultihopqa.json").write_text(json.dumps(drawn), encoding="utf-8")
    (tmp_path / "2wikimultihopqa_corpus.json").write_text(json.dumps(corpus), encoding="utf-8")

    data = load_dataset("2wikimultihopqa", tmp_path)

    assert len(data.questions) == 6
    assert data.gold_coverage == 1.0
    first = drawn[0]
    film = next(p for p in data.passages if p.title == first["context"][0][0])
    assert film.text == " ".join(first["context"][0][1])


def test_the_join_check_reads_the_reference_corpus() -> None:
    release = [_row(i) for i in range(4)]
    reference = fresh.corpus_of(release, " ")
    assert fresh.join_check(release, release, reference, " ") == (1.0, 12)
    assert fresh.join_check(release, release, reference, "")[0] < 1.0


def test_list_of_dict_contexts_are_read() -> None:
    row = {
        "_id": "x",
        "context": [{"title": "A", "sentences": ["s1.", "s2."]}],
        "supporting_facts": [{"title": "A", "sent_id": 1}],
    }
    assert fresh.context_pairs(row) == [("A", ["s1.", "s2."])]
    assert fresh.supporting_pairs(row) == [["A", 1]]


def test_duplicated_release_ids_are_refused() -> None:
    release = [_row(1), _row(1), _row(2)]
    with pytest.raises(SystemExit, match="duplicated ids"):
        fresh.draw(release, [release[2]], n=1, seed=0)


def test_overlap_counts_shared_gold_titles() -> None:
    seen = [_row(1)]
    twin = dict(_row(2), supporting_facts=[["Film 1", 1], ["Director 2", 0]])
    assert fresh.overlap([twin, _row(3)], seen) == {
        "share_a_gold_title": 1,
        "identical_gold_set": 0,
    }


def test_main_refuses_a_release_missing_an_excluded_question_before_the_join(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The join check reads the excluded rows from the release; it must not
    crash on one that is missing before the refusal can say why."""
    release = [_row(i) for i in range(6)]
    excluded = [_row(0), _row(99)]
    (tmp_path / "release.json").write_text(json.dumps(release), encoding="utf-8")
    (tmp_path / "excl.json").write_text(json.dumps(excluded), encoding="utf-8")
    (tmp_path / "corpus.json").write_text(
        json.dumps(fresh.corpus_of(excluded, " ")), encoding="utf-8"
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "qa_fresh_questions.py",
            "--dataset",
            "2wikimultihopqa",
            "--release",
            str(tmp_path / "release.json"),
            "--exclude",
            str(tmp_path / "excl.json"),
            "--exclude-corpus",
            str(tmp_path / "corpus.json"),
            "--n",
            "2",
            "--out-dir",
            str(tmp_path / "out"),
        ],
    )
    with pytest.raises(SystemExit, match="not in the release"):
        fresh.main()
    assert not (tmp_path / "out" / "2wikimultihopqa.json").exists()


def test_main_writes_the_questions_file_last(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = [_row(i) for i in range(8)]
    (tmp_path / "release.json").write_text(json.dumps(release), encoding="utf-8")
    (tmp_path / "excl.json").write_text(json.dumps(release[:4]), encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "qa_fresh_questions.py",
            "--dataset",
            "2wikimultihopqa",
            "--release",
            str(tmp_path / "release.json"),
            "--exclude",
            str(tmp_path / "excl.json"),
            "--n",
            "3",
            "--out-dir",
            str(tmp_path / "out"),
            "--report",
            str(tmp_path / "out" / "draw.json"),
        ],
    )
    fresh.main()
    out = tmp_path / "out"
    mtimes = {p.name: p.stat().st_mtime_ns for p in out.iterdir()}
    assert mtimes["2wikimultihopqa.json"] >= max(
        mtimes["2wikimultihopqa_corpus.json"], mtimes["draw.json"]
    )
    assert json.loads((out / "draw.json").read_text())["n"] == 3
