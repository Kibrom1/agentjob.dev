"""Access to the private posting text of the eval set (public.eval_postings).

Two ways in, for two credentials:
  EvalStore       the owner's service key, over PostgREST: reads rejections, reads
                  and writes eval text.
  fetch_postings  the read-only eval_reader login, through psql: downloads the text.

Errors name what failed but never repeat a server's or psql's own message: those
can quote the credential, the row being written, or the posting text.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Callable, Iterator, Mapping, Sequence
from typing import Any
from urllib.parse import parse_qsl, unquote, urlsplit

import httpx

from agentjobs_ingest import USER_AGENT
from agentjobs_ingest.config import ConfigError, Settings
from agentjobs_ingest.evalset import EvalError, Posting, Rejection, parse_postings
from agentjobs_ingest.normalize import classifier_input
from agentjobs_ingest.supabase import auth_headers

#: Rows hold up to 50,000 characters of text each, so pages stay small.
PAGE_SIZE = 100
WRITE_BATCH = 25

PSQL_TIMEOUT_SECONDS = 90
_FETCH_SQL = (
    "select coalesce(json_object_agg(id, json_build_object('title', title, 'body', body) order by id), '{}'::json) "
    "from public.eval_postings"
)


class EvalStore:
    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self._base = f"{settings.supabase_url}/rest/v1"
        self._headers = {**auth_headers(settings.service_role_key), "Accept": "application/json", "User-Agent": USER_AGENT}
        self._client = client or httpx.Client(timeout=httpx.Timeout(60.0))

    def close(self) -> None:
        self._client.close()

    def rejections(self) -> list[Rejection]:
        """Standing "not relevant" rejections of ingested jobs."""
        rows = self._pages(
            "jobs",
            "id,source_name,external_id,title,apply_url,description,source_department",
            {"source": "eq.ingested", "status": "eq.rejected", "rejection_reason": "eq.not_relevant"},
        )
        return [
            Rejection(
                job_id=row["id"],
                posting_id=f"{row['source_name']}:{row['external_id']}",
                title=row["title"],
                url=row["apply_url"],
                description=row["description"],
                department=row["source_department"],
            )
            for row in rows
        ]

    def postings(self) -> dict[str, Posting]:
        return {row["id"]: Posting(row["title"], row["body"]) for row in self._pages("eval_postings", "id,title,body")}

    def collected_jobs(self) -> dict[str, str]:
        """Posting id to job id, for the rows that came from a rejection."""
        return {row["id"]: row["job_id"] for row in self._pages("eval_postings", "id,job_id", {"job_id": "not.is.null"})}

    def save_rejections(self, rejections: Sequence[Rejection]) -> None:
        rows = []
        for rejection in rejections:
            title, body = classifier_input(rejection.title, rejection.department, rejection.description)
            rows.append({"id": rejection.posting_id, "title": title, "body": body, "job_id": rejection.job_id})
        self._write(rows, "merge-duplicates")

    def add_missing(self, postings: Mapping[str, Posting]) -> int:
        """Stores postings that are not there yet; returns how many were added."""
        rows = [{"id": posting_id, "title": item.title, "body": item.body} for posting_id, item in postings.items()]
        return self._write(rows, "ignore-duplicates")

    def _pages(self, table: str, columns: str, filters: Mapping[str, str] | None = None) -> Iterator[dict[str, Any]]:
        """Reads to the first empty page, so a server-side row limit below
        PAGE_SIZE cannot end the read early. Paging by id keeps it stable."""
        last_id: str | None = None
        while True:
            params = {"select": columns, **(filters or {}), "order": "id.asc", "limit": str(PAGE_SIZE)}
            if last_id is not None:
                params["id"] = f"gt.{last_id}"
            rows = self._request("GET", table, params=params)
            if not rows:
                return
            yield from rows
            last_id = rows[-1]["id"]

    def _write(self, rows: Sequence[Mapping[str, object]], resolution: str) -> int:
        written = 0
        for start in range(0, len(rows), WRITE_BATCH):
            saved = self._request(
                "POST",
                "eval_postings",
                params={"on_conflict": "id", "select": "id"},
                headers={"Prefer": f"resolution={resolution},return=representation"},
                json=list(rows[start : start + WRITE_BATCH]),
            )
            written += len(saved)
        return written

    def _request(self, method: str, table: str, headers: Mapping[str, str] | None = None, **kwargs: Any) -> list[dict[str, Any]]:
        action = f"{'reading' if method == 'GET' else 'writing'} {table}"
        try:
            response = self._client.request(method, f"{self._base}/{table}", headers={**self._headers, **(headers or {})}, **kwargs)
        except httpx.HTTPError as exc:
            raise EvalError(f"{action} failed: {type(exc).__name__}") from None
        if response.status_code >= 400:
            raise EvalError(f"{action} failed: HTTP {response.status_code}{_error_code(response)}")
        try:
            rows = response.json()
        except ValueError:
            rows = None
        if not isinstance(rows, list):
            raise EvalError(f"{action} failed: unexpected response")
        return rows


def _error_code(response: httpx.Response) -> str:
    try:
        code = response.json().get("code")
    except (ValueError, AttributeError):
        return ""
    return f", code {code}" if isinstance(code, str) and re.fullmatch(r"[A-Z0-9]{5,10}", code) else ""


# ---------------------------------------------------------------------------
# Read-only download
# ---------------------------------------------------------------------------
def psql_environment(database_url: str, base: Mapping[str, str] = os.environ) -> dict[str, str]:
    """Connection settings for psql as environment variables. Command arguments
    are visible to every process on the machine, so nothing goes there."""
    problem = ConfigError(
        "EVAL_DATABASE_URL must look like postgresql://user:password@host:5432/database, "
        "with special characters in the password percent-encoded"
    )
    try:
        parts = urlsplit(database_url)
        host, port, user, password = parts.hostname, parts.port, parts.username, parts.password
        options = dict(parse_qsl(parts.query))
    except ValueError:
        raise problem from None  # the original error can quote part of the URL
    if parts.scheme not in ("postgres", "postgresql") or not host or not user or not password:
        raise problem
    # An unencoded "/", "?" or "#" in a password moves part of it into the host or path.
    if parts.fragment or not re.fullmatch(r"/?[^/@]*", parts.path):
        raise problem
    if options.keys() - {"sslmode"}:
        raise ConfigError("EVAL_DATABASE_URL supports only the sslmode option")

    environment = {key: value for key, value in base.items() if not key.startswith("PG") and key != "EVAL_DATABASE_URL"}
    return {
        **environment,
        "PGHOST": host,
        "PGPORT": str(port or 5432),
        "PGUSER": unquote(user),
        "PGPASSWORD": unquote(password),
        "PGDATABASE": unquote(parts.path.lstrip("/")) or "postgres",
        "PGSSLMODE": options.get("sslmode", "require"),
        "PGCONNECT_TIMEOUT": "15",
        "PGCLIENTENCODING": "UTF8",
    }


_PSQL_HINTS = (
    ("password authentication failed", "the login was refused; check the eval_reader password"),
    ("not permitted to log in", "eval_reader has no login yet"),
    ("permission denied", "this login may not read eval_postings"),
    ("does not exist", "the database, role or eval_postings table does not exist; are the migrations applied?"),
    ("could not translate host name", "the host name was not found"),
    ("ssl", "the SSL connection failed"),
    ("timeout", "the database did not answer in time"),
    ("connection", "the connection failed"),
)


def _psql_hint(stderr: str) -> str:
    lowered = stderr.lower()
    return next((hint for phrase, hint in _PSQL_HINTS if phrase in lowered), "no further detail is shown, to protect the credential")


def fetch_postings(
    database_url: str,
    run: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> dict[str, Posting]:
    environment = psql_environment(database_url)
    command = ["psql", "-X", "-q", "-A", "-t", "-w", "-v", "ON_ERROR_STOP=1", "-c", _FETCH_SQL]
    try:
        completed = (run or subprocess.run)(
            command,
            env=environment,
            capture_output=True,
            encoding="utf-8",
            timeout=PSQL_TIMEOUT_SECONDS,
            check=False,
        )
    except FileNotFoundError:
        raise EvalError("psql is not installed (install the PostgreSQL client)") from None
    except subprocess.TimeoutExpired:
        raise EvalError(f"downloading the eval text took longer than {PSQL_TIMEOUT_SECONDS} seconds") from None
    if completed.returncode != 0:
        raise EvalError(f"downloading the eval text failed (psql exit {completed.returncode}): {_psql_hint(completed.stderr or '')}")

    try:
        document = json.loads(completed.stdout)
    except ValueError:
        raise EvalError("downloading the eval text failed: psql returned something other than JSON") from None
    postings = parse_postings(document, "eval_postings")
    if not postings:
        raise EvalError("eval_postings is empty; run `eval import` first")
    return postings
