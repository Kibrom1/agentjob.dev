"""The eval set: label files, scoring and comparison. All postings are invented."""

from pathlib import Path

import pytest

from agentjobs_ingest.classify import Relevance
from agentjobs_ingest.evalset import (
    EvalError,
    LabelRow,
    Posting,
    compare,
    format_comparison,
    format_score,
    load_classifier,
    read_labels,
    score,
    write_labels,
)

REAL_LABELS = Path(__file__).parent.parent / "eval" / "labels.tsv"


def row(label, number):
    return LabelRow(label, f"lever:acme:{number}", f"Role {number}", f"https://jobs.example/{number}")


#: Roles 1-4 belong, 5-8 do not, 9 is undecided and has no text.
LABELS = [row("1", n) for n in (1, 2, 3, 4)] + [row("0", n) for n in (5, 6, 7, 8)] + [row("?", 9)]
POSTINGS = {f"lever:acme:{n}": Posting(f"Role {n}", "Invented text.") for n in range(1, 9)}


def accepting(*numbers):
    titles = {f"Role {number}" for number in numbers}
    return lambda title, body: Relevance(title in titles, 0.0, "listed" if title in titles else "not listed")


def test_score_report_shows_precision_recall_and_each_wrong_result_with_its_reason():
    report = format_score(score(accepting(1, 2, 3, 5), LABELS, POSTINGS))
    assert "MISSED  Role 4  (not listed)" in report
    assert "WRONG   Role 5  (listed)" in report
    assert "Role 1 " not in report
    assert "8 labelled postings" in report
    assert "3/4 = 75.0%" in report.splitlines()[-2] and "3/4 = 75.0%" in report.splitlines()[-1]


@pytest.mark.parametrize(
    ("head", "drops"),
    [
        (accepting(1, 2, 3, 5), []),  # equal
        (accepting(1, 2, 3, 4), []),  # better at both
        (accepting(1, 2, 3, 5, 6), ["precision"]),
        (accepting(1, 2), ["recall"]),
        (accepting(1, 5), ["precision", "recall"]),
        (accepting(), ["precision", "recall"]),
    ],
)
def test_compare_fails_when_precision_or_recall_drops(head, drops):
    result = compare(accepting(1, 2, 3, 5), head, LABELS, LABELS, POSTINGS)
    assert result.drops == drops
    assert ("FAILED" in format_comparison(result)) is bool(drops)


def test_compare_catches_a_drop_too_small_for_the_percentage():
    numbers = range(1, 4002)
    labels = [row("1", n) for n in numbers]
    postings = {item.id: Posting(item.title, "Invented text.") for item in labels}
    result = compare(accepting(*numbers), accepting(*numbers[1:]), labels, labels, postings)
    assert result.head.recall_text().endswith("100.0%")
    assert result.drops == ["recall"]


def test_scored_label_without_text_is_an_error_but_an_undecided_one_is_not():
    assert score(accepting(), LABELS, POSTINGS).total == 8  # role 9 has no text and is not scored
    without_text = {key: value for key, value in POSTINGS.items() if key != "lever:acme:3"}
    with pytest.raises(EvalError, match="lever:acme:3  Role 3"):
        score(accepting(), LABELS, without_text)
    with pytest.raises(EvalError, match="no labels to score"):
        score(accepting(), [row("?", 9)], POSTINGS)


def test_compare_lists_added_removed_and_changed_labels():
    head = [row("0", 1), *LABELS[1:7], row("0", 9)]  # 1 changed, 8 removed, 9 decided
    head.append(row("1", 10))
    postings = {**POSTINGS, "lever:acme:9": Posting("Role 9", "x"), "lever:acme:10": Posting("Role 10", "x")}
    result = compare(accepting(2), accepting(2), LABELS, head, postings)
    assert result.label_changes == [
        "added    1       Role 10  [lever:acme:10]",
        "removed  0       Role 8  [lever:acme:8]",
        "changed  1 -> 0  Role 1  [lever:acme:1]",
        "changed  ? -> 0  Role 9  [lever:acme:9]",
    ]
    report = format_comparison(result)
    assert all(change in report for change in result.label_changes)


def test_real_labels_file_parses_and_survives_a_rewrite_unchanged(tmp_path):
    labels = read_labels(REAL_LABELS)  # raises on duplicate ids and unknown labels
    assert len([item for item in labels if item.label in "01"]) >= 83
    write_labels(tmp_path / "labels.tsv", labels)
    assert (tmp_path / "labels.tsv").read_bytes() == REAL_LABELS.read_bytes()


@pytest.mark.parametrize(
    ("lines", "message"),
    [
        (["label\tid"], "first line"),
        (["2\tlever:acme:1\tRole\thttps://x.example"], "unknown label"),
        (["1\tlever:acme:1\tRole"], "4 tab-separated columns"),
        (["1\tlever:acme:1\tA\tu", "0\tlever:acme:1\tB\tu"], "duplicate id lever:acme:1"),
    ],
)
def test_bad_labels_files_are_refused(tmp_path, lines, message):
    path = tmp_path / "labels.tsv"
    header = [] if message == "first line" else ["label\tid\ttitle\turl"]
    path.write_text("\n".join(header + lines) + "\n", encoding="utf-8")
    with pytest.raises(EvalError, match=message):
        read_labels(path)


def test_titles_cannot_break_the_file(tmp_path):
    path = tmp_path / "labels.tsv"
    write_labels(path, [LabelRow("0", "lever:acme:1", "Agent\tEngineer\r\n1\tlever:acme:2", "https://jobs.example/1")])
    assert read_labels(path) == [LabelRow("0", "lever:acme:1", "Agent Engineer 1 lever:acme:2", "https://jobs.example/1")]


def test_load_classifier_runs_another_version_of_the_rules(tmp_path):
    path = tmp_path / "classify.py"
    path.write_text(
        "from __future__ import annotations\n"
        "from dataclasses import dataclass\n"
        "@dataclass(frozen=True, slots=True)\n"
        "class Relevance:\n    relevant: bool\n    reason: str\n"
        "def assess_relevance(title, body):\n    return Relevance('Agent' in title, 'stand-in')\n",
        encoding="utf-8",
    )
    classifier = load_classifier(path)
    assert classifier("Agent Engineer", "").relevant and not classifier("Baker", "").relevant

    path.write_text("raise RuntimeError('broken')\n", encoding="utf-8")
    with pytest.raises(EvalError, match="cannot load a classifier"):
        load_classifier(path)
