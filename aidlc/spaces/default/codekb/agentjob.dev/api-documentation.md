# API Documentation

## HTTP Routes (`src/app/api/`; handlers not read in depth)
| Route | Method | Purpose |
|---|---|---|
| `/api/cron/digest`, `/api/cron/maintenance` | GET | scheduled jobs (bearer `CRON_SECRET`) |
| `/api/ops/report` | GET | ops flags (bearer `CRON_SECRET`) |
| `/api/jobs/recent` | GET | public recent listings |
| `/api/health` | GET | health check |
| `/api/stripe/webhook` | POST | payment events |
| `/api/unsubscribe/[token]` | POST, GET | one-click unsubscribe |
| `/api/csp-report` | POST | CSP violation reports |

## Admin Server Actions (`src/app/admin/actions.ts`)
- `updateJobAction(formData)`: `jobId` (uuid), `action` (`reject|restore|extend|feature|unfeature`), `days` (1-365, default 30), `returnTo`. No reason field (`:15-23`).
- `createJobAction`: publishes a curated listing (`source='admin'`).
- Auth: Basic auth in `src/proxy.ts`, re-checked by `assertAdmin()`. One shared credential, so there is no per-admin identity.

## Database RPCs (service_role)
| RPC | Signature or behaviour |
|---|---|
| `upsert_ingested_jobs` | `(source_name, jobs, close_missing, allow_empty, force_close, keep_ids, fetched_count)`; returns inserted, updated, skipped, failed, closed, close_skipped, blocked, errors; up to 2000 jobs |
| `log_ingestion_run` | one row per source per run |
| `admin_update_job` | `(job_id, action, days)` returns the job row |
| `admin_create_job`, `admin_stats` | curated publish; dashboard counters |
| `block_company`, `unblock_company` | takedown; block sets live ingested rows to `rejected` |
| `run_maintenance` | expiry and retention purges |

## Internal Python Contract
`assess_relevance(title: str, body: str) -> Relevance(relevant: bool, score: float, reason: str)`.
Reasons: `not an engineering title`, `excluded title`, `core term in title`, `domain title`, `inference infrastructure role`, `body signals`, `insufficient agent evidence`, `insufficient agent/LLM signal`.

## Eval Data Contract
- `labels.tsv`: tab-separated `label`, `id` (`provider:board:external_id`), `title`, `url`; labels `1`, `0`, `?`.
- `bodies.json`: `{id: {title, body}}`, as read by `run_eval.py:29-30`.

## Outbound APIs
Greenhouse `boards-api.greenhouse.io/v1/boards/{board}/jobs`, Lever `api.lever.co/v0/postings/{board}`, Ashby `api.ashbyhq.com/posting-api/job-board/{board}`; Stripe and Resend from the web app.
