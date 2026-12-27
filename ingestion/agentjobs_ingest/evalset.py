"""The relevance eval set: labels, scoring and comparison.

labels.tsv holds one hand-checked answer per posting: 1 = belongs on the board,
0 = does not, ? = undecided (not scored). The posting text is kept out of git and
passed in separately; a scored label without text is always an error, never a
skipped row.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import count
from pathlib import Path
from typing import Literal, Protocol

COLUMNS = ("label", "id", "title", "url")
SCORED_LABELS = ("0", "1")
LABELS = (*SCORED_LABELS, "?")

_CELL_BREAKS = re.compile(r"[\t\r\n]+")
_module_ids = count()


class EvalError(Exception):
    """The eval set cannot be read or scored. Messages never hold posting text."""


class Verdict(Protocol):
    relevant: bool
    reason: str


Classifier = Callable[[str, str], Verdict]


@dataclass(frozen=True, slots=True)
class LabelRow:
    label: str
    id: str
    title: str
    url: str


@dataclass(frozen=True, slots=True)
class Posting:
    """The (title, body) the classifier reads."""

    title: str
    body: str


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------
def _write_atomically(path: Path, text: str) -> None:
    """An interrupted write must not leave a half-written file behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    try:
        temporary.write_text(text, encoding="utf-8", newline="\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def read_labels(path: Path) -> list[LabelRow]:
    try:
        lines = path.read_text(encoding="utf-8").split("\n")
    except (OSError, UnicodeDecodeError) as exc:
        raise EvalError(f"cannot read labels file {path}: {type(exc).__name__}") from exc
    if tuple(lines[0].split("\t")) != COLUMNS:
        raise EvalError(f"{path}: the first line must be the columns {', '.join(COLUMNS)}")

    rows: list[LabelRow] = []
    seen: set[str] = set()
    for number, line in enumerate(lines[1:], start=2):
        if not line:
            continue
        cells = line.split("\t")
        if len(cells) != len(COLUMNS):
            raise EvalError(f"{path}:{number}: expected {len(COLUMNS)} tab-separated columns, got {len(cells)}")
        row = LabelRow(*cells)
        if row.label not in LABELS:
            raise EvalError(f"{path}:{number}: unknown label {row.label!r}; use one of {', '.join(LABELS)}")
        if not row.id or re.search(r"\s", row.id):
            raise EvalError(f"{path}:{number}: the id must be set and hold no spaces")
        if row.id in seen:
            raise EvalError(f"{path}:{number}: duplicate id {row.id}")
        seen.add(row.id)
        rows.append(row)
    return rows


def write_labels(path: Path, rows: Sequence[LabelRow]) -> None:
    lines = ["\t".join(COLUMNS)]
    for row in rows:
        lines.append("\t".join(_CELL_BREAKS.sub(" ", cell).strip() for cell in (row.label, row.id, row.title, row.url)))
    _write_atomically(path, "\n".join(lines) + "\n")


def parse_postings(document: object, origin: str) -> dict[str, Posting]:
    if not isinstance(document, Mapping):
        raise EvalError(f"{origin}: expected a JSON object of postings by id")
    postings: dict[str, Posting] = {}
    for posting_id, item in document.items():
        if not isinstance(item, Mapping) or not all(isinstance(item.get(key), str) for key in ("title", "body")):
            raise EvalError(f"{origin}: posting {posting_id} needs a text title and body")
        postings[str(posting_id)] = Posting(title=item["title"], body=item["body"])
    return postings


def read_postings(path: Path) -> dict[str, Posting]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        # Only the error type: a JSON error can quote the document.
        raise EvalError(f"cannot read posting text file {path}: {type(exc).__name__}") from None
    return parse_postings(document, str(path))


def write_postings(path: Path, postings: Mapping[str, Posting]) -> None:
    document = {posting_id: {"title": posting.title, "body": posting.body} for posting_id, posting in postings.items()}
    _write_atomically(path, json.dumps(document, ensure_ascii=False, indent=1) + "\n")


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class WrongResult:
    kind: Literal["MISSED", "WRONG"]
    title: str
    reason: str


@dataclass(frozen=True, slots=True)
class Score:
    true_positives: int
    false_positives: int
    false_negatives: int
    true_negatives: int
    wrong: tuple[WrongResult, ...]

    @property
    def total(self) -> int:
        return self.true_positives + self.false_positives + self.false_negatives + self.true_negatives

    @property
    def precision(self) -> Fraction:
        """Accepted postings that belong. Accepting nothing counts as 0."""
        return Fraction(self.true_positives, max(self.true_positives + self.false_positives, 1))

    @property
    def recall(self) -> Fraction:
        """Belonging postings that were accepted. None to accept counts as 0."""
        return Fraction(self.true_positives, max(self.true_positives + self.false_negatives, 1))

    def precision_text(self) -> str:
        return f"{self.true_positives}/{self.true_positives + self.false_positives} = {float(self.precision):.1%}"

    def recall_text(self) -> str:
        return f"{self.true_positives}/{self.true_positives + self.false_negatives} = {float(self.recall):.1%}"


def score(classifier: Classifier, labels: Sequence[LabelRow], postings: Mapping[str, Posting]) -> Score:
    scored = [row for row in labels if row.label in SCORED_LABELS]
    if not scored:
        raise EvalError("there are no labels to score")
    missing = [row for row in scored if row.id not in postings]
    if missing:
        names = "\n".join(f"  {row.id}  {row.title}" for row in missing)
        raise EvalError(f"{len(missing)} scored label(s) have no stored posting text:\n{names}")

    counts = {(wanted, accepted): 0 for wanted in (True, False) for accepted in (True, False)}
    wrong: list[WrongResult] = []
    for row in scored:
        verdict = classifier(postings[row.id].title, postings[row.id].body)
        wanted = row.label == "1"
        accepted = bool(verdict.relevant)
        counts[wanted, accepted] += 1
        if wanted != accepted:
            wrong.append(WrongResult("MISSED" if wanted else "WRONG", row.title, verdict.reason))
    return Score(
        true_positives=counts[True, True],
        false_positives=counts[False, True],
        false_negatives=counts[True, False],
        true_negatives=counts[False, False],
        wrong=tuple(wrong),
    )


def format_score(result: Score) -> str:
    lines = [f"{item.kind:<6}  {item.title}  ({item.reason})" for item in result.wrong]
    if lines:
        lines.append("")
    lines += [
        f"{result.total} labelled postings",
        f"precision (accepted that belong): {result.precision_text()}",
        f"recall (belonging that were accepted): {result.recall_text()}",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Comparing a change with its base branch
# ---------------------------------------------------------------------------
def load_classifier(path: Path) -> Classifier:
    """Loads assess_relevance from a classify.py that is not the installed one."""
    name = f"_eval_classifier_{next(_module_ids)}"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise EvalError(f"cannot load a classifier from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look their module up while the file runs
    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        del sys.modules[name]
        raise EvalError(f"cannot load a classifier from {path}: {type(exc).__name__}: {exc}") from exc
    classifier = getattr(module, "assess_relevance", None)
    if not callable(classifier):
        raise EvalError(f"{path} has no assess_relevance function")
    return classifier


def label_changes(base: Sequence[LabelRow], head: Sequence[LabelRow]) -> list[str]:
    before = {row.id: row for row in base}
    after = {row.id: row for row in head}
    lines = [f"added    {row.label}       {row.title}  [{row.id}]" for row in head if row.id not in before]
    lines += [f"removed  {row.label}       {row.title}  [{row.id}]" for row in base if row.id not in after]
    lines += [
        f"changed  {before[row.id].label} -> {row.label}  {row.title}  [{row.id}]"
        for row in head
        if row.id in before and before[row.id].label != row.label
    ]
    return lines


@dataclass(frozen=True, slots=True)
class Comparison:
    base: Score
    head: Score
    label_changes: list[str]

    @property
    def drops(self) -> list[str]:
        """Exact fractions, so a drop too small to show in a percentage still counts."""
        return [
            name
            for name, base, head in (
                ("precision", self.base.precision, self.head.precision),
                ("recall", self.base.recall, self.head.recall),
            )
            if head < base
        ]


def compare(
    base_classifier: Classifier,
    head_classifier: Classifier,
    base_labels: Sequence[LabelRow],
    head_labels: Sequence[LabelRow],
    postings: Mapping[str, Posting],
) -> Comparison:
    """Scores both classifiers on the head labels."""
    return Comparison(
        base=score(base_classifier, head_labels, postings),
        head=score(head_classifier, head_labels, postings),
        label_changes=label_changes(base_labels, head_labels),
    )


def format_comparison(result: Comparison) -> str:
    lines = [f"Label changes: {len(result.label_changes) or 'none'}"]
    lines += [f"  {change}" for change in result.label_changes]
    lines += [
        "",
        f"Both filters scored on this change's {result.head.total} labelled postings:",
        f"  precision  base {result.base.precision_text()}  ->  this change {result.head.precision_text()}",
        f"  recall     base {result.base.recall_text()}  ->  this change {result.head.recall_text()}",
    ]
    if result.head.wrong:
        lines += ["", "Still wrong with this change:"]
        lines += [f"  {item.kind:<6}  {item.title}  ({item.reason})" for item in result.head.wrong]
    lines += ["", f"FAILED: lower {' and '.join(result.drops)} than the base branch" if result.drops else "PASSED"]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Collecting rejections
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Rejection:
    """An ingested job an admin rejected as not relevant, with its stored text."""

    job_id: str
    posting_id: str
    title: str
    url: str
    description: str
    #: None = ingested before departments were recorded: the text cannot be rebuilt.
    department: str | None


@dataclass(frozen=True, slots=True)
class CollectionPlan:
    #: Rejections to store and label 0: new ones, and ones labelled ? so far.
    added: list[Rejection]
    settled: list[Rejection]
    conflicts: list[Rejection]
    without_department: list[Rejection]
    #: Labels a rejection added that no longer stands (restored, or another reason).
    withdrawn: list[LabelRow]


def plan_collection(
    labels: Sequence[LabelRow],
    rejections: Sequence[Rejection],
    collected_jobs: Mapping[str, str],
) -> CollectionPlan:
    """collected_jobs maps the posting id of each earlier collected row to its job id."""
    current = {row.id: row.label for row in labels}
    plan = CollectionPlan([], [], [], [], [])
    for rejection in rejections:
        label = current.get(rejection.posting_id)
        if label == "0":
            continue
        if label == "1":
            plan.conflicts.append(rejection)
        elif rejection.department is None:
            plan.without_department.append(rejection)
        elif label == "?":
            plan.settled.append(rejection)
        else:
            plan.added.append(rejection)

    standing = {rejection.job_id for rejection in rejections}
    plan.withdrawn.extend(
        row for row in labels if row.label == "0" and row.id in collected_jobs and collected_jobs[row.id] not in standing
    )
    return plan


def apply_collection(labels: Sequence[LabelRow], plan: CollectionPlan) -> list[LabelRow]:
    settled = {rejection.posting_id for rejection in plan.settled}
    rows = [LabelRow("0", row.id, row.title, row.url) if row.id in settled else row for row in labels]
    rows += [LabelRow("0", rejection.posting_id, rejection.title, rejection.url) for rejection in plan.added]
    return rows
