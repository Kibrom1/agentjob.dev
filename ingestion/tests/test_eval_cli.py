"""The `eval` commands against a stand-in Supabase and a stand-in psql.

All postings are invented; label files live in pytest's temporary folder.
"""

import json
import subprocess
from urllib.parse import parse_qs

import httpx
import pytest
import respx

from agentjobs_ingest import cli, evalstore
from agentjobs_ingest.evalset import EvalError, read_labels

BASE = "https://x.supabase.co/rest/v1"
SECRET_TEXT = "Invented posting text about LLM agents, LangGraph and MCP tool calling."
AGENT_TEXT = "Research\nBuild LLM agents with LangGraph, MCP and evals."


class FakeSupabase:
    """Just enough PostgREST for the eval store: id paging, filters and upserts."""

    def __init__(self, router):
        self.jobs = []
        self.postings = {}
        self.writes = []
        self.write_failure = None
        router.get(f"{BASE}/jobs").mock(side_effect=self._read_jobs)
        router.get(f"{BASE}/eval_postings").mock(side_effect=self._read_postings)
        router.post(f"{BASE}/eval_postings").mock(side_effect=self._write_postings)

    def reject(self, number, reason="not_relevant", department="Research"):
        self.jobs.append(
            {
                "id": f"00000000-0000-4000-8000-{number:012d}",
                "source": "ingested",
                "status": "rejected",
                "rejection_reason": reason,
                "source_name": "lever:acme",
                "external_id": str(number),
                "title": f"Widget Engineer {number}",
                "apply_url": f"https://jobs.example/{number}",
                "description": SECRET_TEXT,
                "source_department": department,
            }
        )

    @staticmethod
    def _page(request, rows):
        query = {key: values[0] for key, values in parse_qs(request.url.query.decode()).items()}
        assert query["order"] == "id.asc"
        for column, condition in query.items():
            if column in ("select", "order", "limit"):
                continue
            if condition.startswith("eq."):
                rows = [row for row in rows if row[column] == condition[3:]]
            elif condition.startswith("gt."):
                rows = [row for row in rows if row[column] > condition[3:]]
            else:
                assert condition == "not.is.null"
                rows = [row for row in rows if row[column] is not None]
        columns = query["select"].split(",")
        rows = sorted(rows, key=lambda row: row["id"])[: int(query["limit"])]
        return httpx.Response(200, json=[{column: row[column] for column in columns} for row in rows])

    def _read_jobs(self, request):
        return self._page(request, self.jobs)

    def _read_postings(self, request):
        return self._page(request, list(self.postings.values()))

    def _write_postings(self, request):
        if self.write_failure:
            return httpx.Response(400, json=self.write_failure)
        rows = json.loads(request.content)
        self.writes.append(rows)
        overwrite = "merge-duplicates" in request.headers["Prefer"]
        saved = [row for row in rows if overwrite or row["id"] not in self.postings]
        for row in saved:
            self.postings[row["id"]] = {"job_id": None, **row}
        return httpx.Response(201, json=[{"id": row["id"]} for row in saved])


@pytest.fixture
def supabase(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "sb_secret_test")
    with respx.mock(assert_all_called=False) as router:
        yield FakeSupabase(router)


@pytest.fixture
def files(tmp_path, supabase):
    """An eval set with one posting that belongs, already imported."""
    labels, postings = tmp_path / "labels.tsv", tmp_path / "bodies.json"
    labels.write_text("label\tid\ttitle\turl\n1\tlever:acme:1\tAgent Engineer\thttps://jobs.example/1\n", encoding="utf-8")
    postings.write_text(json.dumps({"lever:acme:1": {"title": "Agent Engineer", "body": AGENT_TEXT}}), encoding="utf-8")
    supabase.postings["lever:acme:1"] = {"id": "lever:acme:1", "title": "Agent Engineer", "body": AGENT_TEXT, "job_id": None}
    return ["--labels", str(labels), "--postings", str(postings)]


def labels_of(files):
    return {row.id: row.label for row in read_labels(cli.Path(files[1]))}


def test_collect_adds_text_then_a_zero_label_then_prints_the_score(supabase, files, capsys, monkeypatch):
    supabase.reject(2)
    supabase.reject(3, reason="spam")
    write_labels = cli.evalset.write_labels

    def after_the_text(path, rows):
        assert "lever:acme:2" in supabase.postings
        write_labels(path, rows)

    monkeypatch.setattr(cli.evalset, "write_labels", after_the_text)
    assert cli.main(["eval", "collect", *files]) == 0

    # The same input the classifier saw: department, line break, description.
    assert supabase.postings["lever:acme:2"] == {
        "id": "lever:acme:2",
        "title": "Widget Engineer 2",
        "body": f"Research\n{SECRET_TEXT}",
        "job_id": supabase.jobs[0]["id"],
    }
    assert labels_of(files) == {"lever:acme:1": "1", "lever:acme:2": "0"}
    output = capsys.readouterr().out
    assert "Added as 0 (1):\n  Widget Engineer 2  [lever:acme:2]" in output
    assert "WRONG   Widget Engineer 2  (body signals)" in output
    assert "precision (accepted that belong): 1/2 = 50.0%" in output
    assert SECRET_TEXT not in output
    # The local copy is refreshed, so `eval score` works straight away.
    assert cli.main(["eval", "score", *files]) == 0


def test_second_collect_adds_nothing(supabase, files, capsys):
    supabase.reject(2)
    cli.main(["eval", "collect", *files])
    before = (cli.Path(files[1]).read_bytes(), cli.Path(files[3]).read_bytes(), len(supabase.writes))
    capsys.readouterr()
    assert cli.main(["eval", "collect", *files]) == 0
    assert (cli.Path(files[1]).read_bytes(), cli.Path(files[3]).read_bytes(), len(supabase.writes)) == before
    assert "No new rejections to add." in capsys.readouterr().out


def test_collect_reads_every_page(supabase, files, monkeypatch):
    monkeypatch.setattr(evalstore, "PAGE_SIZE", 2)
    monkeypatch.setattr(evalstore, "WRITE_BATCH", 2)
    for number in range(2, 9):
        supabase.reject(number)
    assert cli.main(["eval", "collect", *files]) == 0
    assert len(labels_of(files)) == 8


def test_rejecting_a_posting_labelled_1_is_a_conflict_and_changes_nothing(supabase, files, capsys):
    supabase.reject(1)
    before = cli.Path(files[1]).read_bytes()
    assert cli.main(["eval", "collect", *files]) == 0
    assert "Conflict" in capsys.readouterr().out
    assert cli.Path(files[1]).read_bytes() == before
    assert supabase.writes == []


def test_undecided_label_becomes_zero_and_is_listed(supabase, files, capsys):
    path = cli.Path(files[1])
    path.write_text(path.read_text() + "?\tlever:acme:2\tWidget Engineer 2\thttps://jobs.example/2\n")
    supabase.reject(2)
    assert cli.main(["eval", "collect", *files]) == 0
    assert labels_of(files)["lever:acme:2"] == "0"
    assert "Changed from ? to 0 (1)" in capsys.readouterr().out


@pytest.mark.parametrize("now", [{"status": "active", "rejection_reason": None}, {"rejection_reason": "spam"}])
def test_withdrawn_rejection_is_reported_and_its_label_left_alone(supabase, files, capsys, now):
    supabase.reject(2)
    cli.main(["eval", "collect", *files])
    capsys.readouterr()
    supabase.jobs[0].update(now)
    assert cli.main(["eval", "collect", *files]) == 0
    assert "Rejection no longer stands; remove the label if it is wrong (1):\n  Widget Engineer 2" in capsys.readouterr().out
    assert labels_of(files)["lever:acme:2"] == "0"


def test_rejection_without_a_recorded_department_is_listed_not_added(supabase, files, capsys):
    supabase.reject(2, department=None)
    supabase.reject(3, department="")  # recorded: the posting has no department
    assert cli.main(["eval", "collect", *files]) == 0
    assert "Not added: department never recorded, so the text cannot be rebuilt (1):\n  Widget Engineer 2" in capsys.readouterr().out
    assert set(labels_of(files)) == {"lever:acme:1", "lever:acme:3"}
    assert supabase.postings["lever:acme:3"]["body"] == f"\n{SECRET_TEXT}"


def test_failed_write_leaves_the_labels_alone_and_does_not_repeat_the_row(supabase, files, capsys):
    supabase.reject(2)
    supabase.write_failure = {"code": "23514", "message": "violates check", "details": f"Failing row contains ({SECRET_TEXT})"}
    before = cli.Path(files[1]).read_bytes()
    assert cli.main(["eval", "collect", *files]) == 1
    captured = capsys.readouterr()
    assert "writing eval_postings failed: HTTP 400, code 23514" in captured.err
    assert SECRET_TEXT not in captured.err + captured.out
    assert cli.Path(files[1]).read_bytes() == before


def test_import_uploads_missing_rows_and_overwrites_nothing(supabase, files, capsys):
    path = cli.Path(files[3])
    path.write_text(json.dumps({"lever:acme:1": {"title": "Changed", "body": "x"}, "lever:acme:2": {"title": "New", "body": "y"}}))
    assert cli.main(["eval", "import", "--postings", str(path)]) == 0
    assert "1 postings added, 1 already stored" in capsys.readouterr().out
    assert supabase.postings["lever:acme:1"]["title"] == "Agent Engineer"
    assert supabase.postings["lever:acme:2"]["job_id"] is None


# ---------------------------------------------------------------------------
# fetch and compare: what the pull request check runs
# ---------------------------------------------------------------------------
DATABASE_URL = "postgresql://eval_reader.ref:p%40ss-w0rd@db.example:6543/postgres"
PASSWORD = "p@ss-w0rd"


def stub_psql(monkeypatch, returncode=0, stdout="", stderr=""):
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs["env"]))
        return subprocess.CompletedProcess(command, returncode, stdout, stderr)

    monkeypatch.setattr(evalstore.subprocess, "run", run)
    monkeypatch.setenv("EVAL_DATABASE_URL", DATABASE_URL)
    return calls


def test_fetch_downloads_the_text_with_the_credential_only_in_the_environment(tmp_path, monkeypatch, capsys):
    document = {"lever:acme:1": {"title": "Agent Engineer", "body": SECRET_TEXT}}
    calls = stub_psql(monkeypatch, stdout=json.dumps(document))
    path = tmp_path / "text" / "bodies.json"
    assert cli.main(["eval", "fetch", "--postings", str(path)]) == 0
    assert json.loads(path.read_text()) == document

    (command, environment), = calls
    assert command[0] == "psql" and not any(PASSWORD in part or "eval_reader" in part for part in command)
    assert environment["PGPASSWORD"] == PASSWORD and environment["PGUSER"] == "eval_reader.ref"
    assert (environment["PGHOST"], environment["PGPORT"], environment["PGSSLMODE"]) == ("db.example", "6543", "require")
    assert "EVAL_DATABASE_URL" not in environment
    captured = capsys.readouterr()
    assert SECRET_TEXT not in captured.out + captured.err


@pytest.mark.parametrize(
    ("returncode", "stdout", "stderr", "message"),
    [
        (2, "", f'FATAL: password authentication failed for "{DATABASE_URL}" {PASSWORD}', "login was refused"),
        (1, SECRET_TEXT, f"ERROR: something new: {SECRET_TEXT} {PASSWORD}", "psql exit 1"),
        (0, f"not json {SECRET_TEXT}", "", "something other than JSON"),
        (0, "{}", "", "eval_postings is empty"),
    ],
)
def test_failed_fetch_prints_neither_the_credential_nor_posting_text(tmp_path, monkeypatch, capsys, returncode, stdout, stderr, message):
    stub_psql(monkeypatch, returncode, stdout, stderr)
    path = tmp_path / "bodies.json"
    assert cli.main(["eval", "fetch", "--postings", str(path)]) == 1
    captured = capsys.readouterr()
    assert message in captured.err
    for secret in (PASSWORD, "p%40ss-w0rd", DATABASE_URL, SECRET_TEXT):
        assert secret not in captured.out + captured.err
    assert not path.exists()


def test_fetch_without_a_usable_credential_explains_itself(monkeypatch, capsys):
    monkeypatch.delenv("EVAL_DATABASE_URL", raising=False)
    assert cli.main(["eval", "fetch"]) == 2
    assert "forks" in capsys.readouterr().err
    monkeypatch.setenv("EVAL_DATABASE_URL", f"postgresql://eval_reader:{PASSWORD}/oops@db.example:port/postgres")
    assert cli.main(["eval", "fetch"]) == 2
    captured = capsys.readouterr()
    assert "must look like" in captured.err and "ss-w0rd" not in captured.err


def test_missing_psql_is_reported(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError("psql")

    with pytest.raises(EvalError, match="psql is not installed"):
        evalstore.fetch_postings(DATABASE_URL, run=missing)


def test_compare_exit_code_follows_the_result(files, tmp_path, capsys):
    accept, refuse = tmp_path / "accept.py", tmp_path / "refuse.py"
    for path, answer in ((accept, True), (refuse, False)):
        path.write_text(
            "from types import SimpleNamespace\n"
            f"def assess_relevance(title, body):\n    return SimpleNamespace(relevant={answer}, reason='stand-in')\n"
        )
    # No --base-labels: the base branch has no labels file, so all are listed.
    assert cli.main(["eval", "compare", *files, "--base-classifier", str(refuse), "--classifier", str(accept)]) == 0
    output = capsys.readouterr().out
    assert "PASSED" in output and "added    1       Agent Engineer" in output
    assert cli.main(["eval", "compare", *files, "--base-classifier", str(accept), "--classifier", str(refuse)]) == 1
    assert "FAILED: lower precision and recall" in capsys.readouterr().out
