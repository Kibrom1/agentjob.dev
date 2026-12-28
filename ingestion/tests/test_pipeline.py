import json

import httpx
import pytest
import respx

from agentjobs_ingest import cli
from agentjobs_ingest.classify import assess_relevance
from agentjobs_ingest.config import SourceConfig
from agentjobs_ingest.http import FetchError, NotFoundError
from agentjobs_ingest.models import FetchResult, SourceReport
from agentjobs_ingest.pipeline import exit_code, run, run_source
from agentjobs_ingest.sources import greenhouse
from agentjobs_ingest.supabase import DatabaseError


class FakeDatabase:
    def __init__(self, fail=False, fail_log=False, outcome=None):
        self.calls = []
        self.kwargs = []
        self.outcome = outcome
        self.logged = []
        self.fail = fail
        self.fail_log = fail_log

    def upsert(self, source_name, jobs, close_missing, **kwargs):
        self.calls.append((source_name, jobs, close_missing))
        self.kwargs.append(kwargs)
        if self.fail:
            raise DatabaseError("boom", 500)
        if self.outcome is not None:
            return self.outcome
        return {"inserted": len(jobs), "updated": 0, "skipped": 0, "failed": 0, "closed": 1, "errors": []}

    def log_run(self, report):
        if self.fail_log:
            raise DatabaseError("log boom", 500)
        self.logged.append(report)


def greenhouse_fetcher(load_fixture):
    def fetch(client, board):
        with respx.mock:
            respx.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs").respond(json=load_fixture("greenhouse_board.json"))
            return greenhouse.fetch(client, board)

    return fetch


def test_pipeline_filters_normalises_and_upserts(load_fixture, source):
    db = FakeDatabase()
    with httpx.Client() as client:
        report = run_source(source, greenhouse_fetcher(load_fixture), client, db)

    assert report.status == "ok"
    assert report.fetched == 3 and report.malformed == 2
    # Only the agent orchestration role is relevant: payments role lacks signal,
    # account executive is excluded.
    assert report.relevant == 1
    (name, jobs, close_missing), = db.calls
    assert name == "greenhouse:acme"
    assert jobs[0].external_id == "4011"
    assert jobs[0].workplace_type == "hybrid"
    assert jobs[0].category_slug in {"multi-agent-systems", "agent-orchestration"}
    # Malformed rows in the feed make the snapshot untrustworthy: never close.
    assert close_missing is False
    assert report.database["inserted"] == 1
    # Every run — success or failure — is logged for observability.
    assert db.logged == [report]
    assert report.started_at is not None and report.finished_at is not None
    assert report.finished_at >= report.started_at


def test_classifier_input_can_be_rebuilt_from_the_stored_row(source, monkeypatch):
    """Including for postings longer than the stored title and description."""
    from agentjobs_ingest import pipeline
    from agentjobs_ingest.models import RawPosting
    from agentjobs_ingest.normalize import DESCRIPTION_MAX, TITLE_MAX, classifier_input

    seen = []

    def recording(title, body):
        seen.append((title, body))
        return assess_relevance(title, body)

    monkeypatch.setattr(pipeline, "assess_relevance", recording)
    paragraph = "<p>Build LLM agents with LangGraph, MCP and evals for enterprise customers.</p>"
    postings = [
        RawPosting(
            external_id=str(index),
            title="Senior  Agent Engineer " * repeat_title,
            location="Remote",
            description_html=paragraph * repeat_text,
            apply_url=f"https://jobs.example/{index}",
            department=department,
        )
        for index, (repeat_title, repeat_text, department) in enumerate([(1, 1, "Research"), (1, 1, None), (20, 2000, "Research")])
    ]
    jobs = pipeline.select_jobs(FetchResult(postings, complete=True), source, SourceReport(source_name=source.source_name))

    assert [classifier_input(job.title, job.source_department, job.description) for job in jobs] == seen
    assert len(jobs) == 3
    # The long posting really was cut, so the equality above covers that case.
    assert jobs[2].title.endswith("…") and len(jobs[2].title) <= TITLE_MAX
    assert jobs[2].description.endswith("…") and len(jobs[2].description) <= DESCRIPTION_MAX


def test_clean_complete_feed_closes_missing(source):
    from agentjobs_ingest.models import RawPosting

    posting = RawPosting(
        external_id="1",
        title="Senior Agent Engineer",
        location="Remote",
        description_html="<p>Build LLM agents with LangGraph, MCP and evals for enterprise customers.</p>",
        apply_url="https://jobs.example/1",
    )
    db = FakeDatabase()
    with httpx.Client() as client:
        report = run_source(source, lambda c, b: FetchResult([posting, posting], complete=True), client, db)
    assert report.closed_missing is True
    assert len(db.calls[0][1]) == 1  # duplicates collapsed by external_id
    assert db.calls[0][2] is True


@pytest.mark.parametrize(
    ("error", "status"),
    [(NotFoundError("x"), "not_found"), (FetchError("x"), "fetch_failed"), (httpx.ReadTimeout("x"), "fetch_failed")],
)
def test_fetch_failures_are_reported_without_db_calls(source, error, status):
    def failing(client, board):
        raise error

    db = FakeDatabase()
    with httpx.Client() as client:
        report = run_source(source, failing, client, db)
    assert report.status == status
    assert db.calls == []
    # Fetch failures are still logged, so a silently-broken source is visible.
    assert db.logged == [report]


def posting(external_id="1", title="Senior Agent Engineer", description="<p>Build LLM agents with LangGraph, MCP and evals for enterprise customers.</p>"):
    from agentjobs_ingest.models import RawPosting

    return RawPosting(
        external_id=external_id,
        title=title,
        location="Remote",
        description_html=description,
        apply_url=f"https://jobs.example/{external_id}",
    )


def test_empty_feed_does_not_close_anything(source):
    # fetched == 0 is indistinguishable from an outage: no database call at all.
    db = FakeDatabase()
    with httpx.Client() as client:
        report = run_source(source, lambda c, b: FetchResult([], complete=True), client, db)
    assert report.status == "no_relevant_jobs"
    assert db.calls == []
    assert db.logged == [report]


def test_feed_with_no_relevant_jobs_closes_the_source(source):
    irrelevant = posting("9", title="Account Executive", description="<p>Sell software to enterprise customers.</p>")
    db = FakeDatabase(outcome={"inserted": 0, "updated": 0, "skipped": 0, "failed": 0, "closed": 3, "close_skipped": 0, "errors": []})
    with httpx.Client() as client:
        report = run_source(source, lambda c, b: FetchResult([irrelevant], complete=True), client, db)
    assert report.status == "no_relevant_jobs"
    assert report.fetched == 1 and report.relevant == 0
    assert db.calls == [("greenhouse:acme", [], True)]
    assert db.kwargs == [{"allow_empty": True, "force_close": False, "keep_ids": [], "fetched_count": 1}]
    assert report.database["closed"] == 3


def test_incomplete_or_malformed_feed_never_closes_on_zero_relevant(source):
    irrelevant = posting("9", title="Account Executive", description="<p>Sell software to enterprise customers.</p>")
    for result in (FetchResult([irrelevant], complete=False), FetchResult([irrelevant], complete=True, malformed=1)):
        db = FakeDatabase()
        with httpx.Client() as client:
            report = run_source(source, lambda c, b, r=result: r, client, db)
        assert report.status == "no_relevant_jobs"
        assert db.calls == []


def test_mass_close_rail_is_reported_and_fails_the_run(source):
    irrelevant = posting("9", title="Account Executive", description="<p>Sell software to enterprise customers.</p>")
    db = FakeDatabase(outcome={"inserted": 0, "updated": 0, "skipped": 0, "failed": 0, "closed": 0, "close_skipped": 40, "errors": []})
    with httpx.Client() as client:
        report = run_source(source, lambda c, b: FetchResult([irrelevant], complete=True), client, db)
    assert report.status == "close_skipped"
    assert "--force-close" in (report.error or "")
    assert exit_code([report, SourceReport(source_name="x:y")], strict=False) == 1
    assert db.logged == [report]


def test_force_close_is_passed_through(source):
    irrelevant = posting("9", title="Account Executive", description="<p>Sell software to enterprise customers.</p>")
    db = FakeDatabase()
    with httpx.Client() as client:
        run_source(source, lambda c, b: FetchResult([irrelevant], complete=True), client, db, force_close=True)
        run([source], {"greenhouse": lambda c, b: FetchResult([posting()], complete=True)}, client, db, force_close=True)
    assert db.kwargs[0]["force_close"] is True and db.kwargs[1]["force_close"] is True


def test_normalizer_rejected_postings_are_kept_not_closed(source, caplog):
    short = posting("2", description="<p>Build LLM agents with LangGraph and MCP.</p>")  # relevant but too short to normalise
    good = posting("1")
    db = FakeDatabase()
    with httpx.Client() as client, caplog.at_level("WARNING"):
        report = run_source(source, lambda c, b: FetchResult([good, short], complete=True), client, db)
    assert report.rejected_by_normalizer == 1 and report.unknown_ids == ["2"]
    assert db.calls[0][2] is True  # still closes genuinely-gone jobs
    assert db.kwargs[0]["keep_ids"] == ["2"]
    assert "rejected by the normalizer" in caplog.text


def test_dry_run_and_database_failure(load_fixture, source):
    with httpx.Client() as client:
        dry = run_source(source, greenhouse_fetcher(load_fixture), client, None)
        failed_db = FakeDatabase(fail=True)
        failed = run_source(source, greenhouse_fetcher(load_fixture), client, failed_db)
    assert dry.status == "dry_run" and dry.relevant == 1
    assert failed.status == "db_failed" and "boom" in (failed.error or "")
    # A dry run has no database to log to; a real database still gets the
    # failure logged so it shows up in the ops report.
    assert failed_db.logged == [failed]


def test_logging_failure_does_not_fail_the_pipeline(load_fixture, source):
    db = FakeDatabase(fail_log=True)
    with httpx.Client() as client:
        report = run_source(source, greenhouse_fetcher(load_fixture), client, db)
    assert report.status == "ok"
    assert report.database["inserted"] == 1


def test_run_dispatches_by_provider(source):
    other = SourceConfig(provider="lever", board="beta", company="Beta")
    seen = []

    def fake(name):
        def fetch(client, board):
            seen.append((name, board))
            return FetchResult([], complete=True)

        return fetch

    with httpx.Client() as client:
        reports = run([source, other], {"greenhouse": fake("gh"), "lever": fake("lv")}, client, None)
    assert seen == [("gh", "acme"), ("lv", "beta")]
    assert [r.source_name for r in reports] == ["greenhouse:acme", "lever:beta"]


def report(status):
    return SourceReport(source_name="x:y", status=status)


def test_exit_codes():
    assert exit_code([report("ok"), report("not_found")], strict=False) == 0
    assert exit_code([report("ok"), report("not_found")], strict=True) == 1
    assert exit_code([report("ok"), report("fetch_failed")], strict=False) == 1
    assert exit_code([report("ok"), report("db_failed")], strict=False) == 1
    assert exit_code([report("ok"), report("close_skipped")], strict=False) == 1
    assert exit_code([report("fetch_failed"), report("not_found")], strict=False) == 2
    assert exit_code([report("dry_run")], strict=False) == 0
    assert exit_code([], strict=False) == 2


def test_cli_dry_run_end_to_end(tmp_path, load_fixture, capsys, monkeypatch):
    config = tmp_path / "sources.yaml"
    config.write_text("sources:\n  - provider: greenhouse\n    board: acme\n    company: Acme AI\n", encoding="utf-8")
    output = tmp_path / "summary.json"
    monkeypatch.delenv("SUPABASE_URL", raising=False)

    with respx.mock:
        respx.get("https://boards-api.greenhouse.io/v1/boards/acme/jobs").respond(json=load_fixture("greenhouse_board.json"))
        code = cli.main(["run", "--dry-run", "--config", str(config), "--output", str(output)])

    assert code == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["dry_run"] is True
    assert summary["totals"] == {"fetched": 3, "relevant": 1, "failed_sources": 0}
    assert json.loads(output.read_text()) == summary


def test_cli_requires_credentials_for_live_runs(tmp_path, monkeypatch, capsys):
    config = tmp_path / "sources.yaml"
    config.write_text("sources:\n  - provider: lever\n    board: acme\n    company: Acme\n", encoding="utf-8")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    assert cli.main(["run", "--config", str(config)]) == 2
    assert "SUPABASE_URL" in capsys.readouterr().err


def test_cli_rejects_unknown_source_filter(tmp_path, capsys):
    config = tmp_path / "sources.yaml"
    config.write_text("sources:\n  - provider: lever\n    board: acme\n    company: Acme\n", encoding="utf-8")
    assert cli.main(["run", "--dry-run", "--config", str(config), "--source", "ashby:nope"]) == 2
    assert "unknown source" in capsys.readouterr().err


def test_bundled_sources_file_is_valid(capsys):
    assert cli.main(["validate-config"]) == 0
    assert "sources OK" in capsys.readouterr().out
