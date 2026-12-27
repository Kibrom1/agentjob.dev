## Developer Code Scan Results

Repo: agentjob.dev. Commit dc0dc1c (main line) plus uncommitted work in the tree on branch `chore/enable-aidlc`. Depth: Minimal. Nothing was executed (no tests, builds or programs); only read, list and search commands plus read-only git and AI-DLC queries.

### Scan Coverage
- **Analyzed deeply**:
  - `ingestion/agentjobs_ingest/`
  - `ingestion/tests/`
  - `ingestion/eval/run_eval.py`
  - `ingestion/eval/labels.tsv`
  - `ingestion/eval/.gitignore`
  - `ingestion/pyproject.toml`
  - `ingestion/sources.yaml`
  - `supabase/migrations/`
  - `.github/workflows/`
  - `src/app/admin/`
  - `src/components/admin/`
  - `src/lib/admin/`
  - `src/lib/supabase/admin.ts`
  - `src/lib/ops/report.ts`
  - `src/proxy.ts`
  - `db/tests/30_admin.test.sql`
  - `scripts/test-db.sh`
  - `scripts/check-migrations.sh`
  - `tests/unit/migration-hygiene.test.ts`
  - `vercel.json`
  - `vercel-ignore-build.sh`
  - `package.json`
  - `README.md`
- **Skimmed only**:
  - `src/` outside the entries above (public pages, posting, payments, digest, email, API routes; noted by file name and searched, not read)
  - `tests/` other than `migration-hygiene.test.ts`
  - `db/tests/` other than `30_admin.test.sql` (searched for reject/retention)
  - `db/seed/`, `supabase/seed.sql`, `supabase/config.toml`
  - `docs/`
  - `scripts/` other than the two above
  - root config files (`next.config.ts`, `tsconfig.json`, `vitest.config.mts`, `postcss.config.mjs`, `eslint.config.mjs` diff only)
- **Left out**:
  - `node_modules/`, `.next/`, Python caches and virtualenvs
  - `ingestion/eval/bodies.json` (gitignored third-party job text; only its size and the way `run_eval.py` reads it are known)
  - `.env*` files with values (not read)
  - AI-DLC install (`.claude/`, `aidlc/`)

### Packages Found
- agentjobs (root) — Next.js web app — TypeScript — public job board, paid posting, digest, admin console
- agentjobs-ingest (`ingestion/`) — CLI package — Python 3.11+ — fetch ATS boards, filter, normalise, upsert
- `supabase/` — migrations — SQL — schema, RLS, RPCs
- `db/`, `tests/` — SQL, Vitest and Playwright tests

### Build System
- **Type**: npm (root); setuptools via `pyproject.toml` (`ingestion/`); Supabase CLI migrations
- **Config Files**: `package.json`, `package-lock.json`, `ingestion/pyproject.toml`, `vercel.json`, `supabase/config.toml`, `.nvmrc`
- **Build Dependencies**: web app and ingestion share no code; they are coupled only through the database. `normalize.py` mirrors the SQL CHECK constraints.

### APIs Discovered
- Next.js route handlers — `src/app/api/` — 8 routes (cron digest, cron maintenance, csp-report, health, jobs/recent, ops/report, stripe/webhook, unsubscribe/[token])
- Next.js server actions — `src/app/admin/actions.ts` — `updateJobAction`, `createJobAction`
- Postgres RPCs via PostgREST — `supabase/migrations/` — `upsert_ingested_jobs`, `log_ingestion_run`, `admin_update_job`, `admin_create_job`, `admin_stats`, `block_company`, `unblock_company`, `run_maintenance`, `search_jobs`, plus posting and digest RPCs
- Outbound — `ingestion/agentjobs_ingest/sources/` — Greenhouse, Lever, Ashby public job board APIs
- CLI — `python -m agentjobs_ingest run|validate-config` (`cli.py:30-39`)

### Frameworks & Libraries
- next 16.4.6, react 19.3.0 — web
- @supabase/supabase-js 2.116.0, stripe 22.6.2, zod 4.6.7 — data, payments, validation
- typescript 6.0.3, eslint 9.39.5, vitest 5.0.0, playwright 1.56.0 — tooling
- httpx 0.28.1, markdownify 1.2.3, PyYAML 6.0.3 — ingestion
- pytest 9.1.1, respx 0.23.1 — ingestion tests
- No LLM or ML library anywhere: the classifier is regular expressions only.

### Test Coverage
- **Test Directories**: `ingestion/tests/`, `tests/unit/`, `tests/e2e/`, `db/tests/`
- **Test Frameworks**: pytest + respx, Vitest, Playwright, psql SQL contract tests
- **Coverage Config**: absent (no coverage tool or threshold in either package)

### Code Quality Indicators
- **Linting**: ESLint (`eslint.config.mjs`), TypeScript typecheck. No Python linter or formatter configured.
- **CI/CD**: `ci.yml` (app, launch placeholders, ingestion pytest, database, e2e), `ingest.yml` (daily ingestion), `agentjob-scheduled-tasks.yml` (manual fallback), `agp-workflow.yml` (Sonatype dependency agent)
- **Documentation**: good README and migration header comments; runbooks in `docs/runbooks/`

### Technical Debt Signals
- Admin rejection records no reason, actor or timestamp (`supabase/migrations/20260916000200_admin_operations.sql:30-34`).
- `rejected` is one status for different causes: admin Reject, company takedown (`20261116000200_company_blocklist.sql:51-56`), and refunds or disputes (README section 6).
- The classifier's decision (`Relevance.score`, `.reason`) is discarded at `ingestion/agentjobs_ingest/pipeline.py:43`; classifier-excluded postings leave no record.
- The eval set cannot run outside this machine: `ingestion/eval/bodies.json` is gitignored and `ingestion/eval/` is untracked; CI never runs `run_eval.py`.
- `run_eval.py` has no baseline comparison, always returns 0 (`run_eval.py:40`), and raises `KeyError` for a labelled id missing from `bodies.json` (`run_eval.py:29`).
- The inference-infrastructure rule in `classify.py` and its tests are uncommitted, so scheduled ingestion does not run it.
- README still says 6 migrations (there are 15) and omits `eval/`.

## Handoff Summary
- **Intent-relevant finding**: the only admin signal today is `jobs.status = 'rejected'`. Facts for the next stage:
  - **How an admin rejects**: Reject button (`src/components/admin/job-actions.tsx:12-23`, shown for `active`, `draft`, `pending_payment`, `payment_expired`; not for `expired`) → `updateJobAction` (`src/app/admin/actions.ts:28-56`, input schema `:15-23` has no reason field) → RPC `admin_update_job` (`20260916000200_admin_operations.sql:30-34`). One click, no confirmation.
  - **What is stored**: only `status='rejected'` and `is_featured=false`. No reason column exists on `jobs` (`20260915000000_core_schema.sql:145-204`). No audit table. `updated_at` (trigger, `core_schema.sql:279-281`) is the only time indication and is not a dedicated rejection timestamp.
  - **Reason kept**: no. `company_blocklist.reason` (`company_blocklist.sql:21`) is per company, not per job.
  - **Reversal**: Restore sets `active` again and leaves no history (`admin_operations.sql:36-45`).
  - **Text retained**: yes. The rejected row keeps title, company, category, tags, full Markdown description (up to 50,000 characters, `core_schema.sql:163`), `source_name` and `external_id`. Ingestion does not update rejected rows (`20261116000300_ingestion_close_safety.sql:140`, counted as `skipped` at `:143-144`), so the text stays frozen.
  - **How long**: ingested and admin-curated rejected rows are never deleted. Only `source='employer'` non-live rows are purged after 24 months (`20261116000400_data_retention.sql:70-77`); the public statement is at `src/app/privacy/page.tsx:72-76`.
  - **Visibility**: rejected rows are hidden from the public by RLS (`core_schema.sql:536-539`); the admin list shows title, company and source but no description or link for non-active rows (`src/app/admin/page.tsx:176-188`).
  - **Join key to eval labels**: `labels.tsv` id is `provider:board:external_id`, which equals `jobs.source_name || ':' || jobs.external_id`.
  - **Not the classifier's exact input**: the classifier sees `department + "\n" + html_to_markdown(html)` (`pipeline.py:42`); the database stores the description without department, truncated at 50,000 characters (`normalize.py:133`, `:43-51`). Department is not stored.
- **Classifier**: `ingestion/agentjobs_ingest/classify.py:135-164` `assess_relevance(title, body)`; rules are module constants (`:22-121`), thresholds `MIN_AGENT_HITS=2`, `RELEVANCE_THRESHOLD=8.0` (`:98-99`), `MIN_SERVING_HITS=2` (`:121`). Single caller in ingestion: `pipeline.py:43`; also `eval/run_eval.py:30`.
- **Eval set**: `labels.tsv` has 106 rows: 49 belong (`1`), 34 do not (`0`), 23 borderline (`?`, unscored), so 83 are scored. Precision and recall are printed (`run_eval.py:36-39`).
- **Scheduling**: GitHub Actions `ingest.yml` daily at 11:15 UTC (`:4-7`) plus manual dispatch with `dry_run`, `source`, `force_close`; runs `--strict` (`:57`). A merged rule change takes effect on the next run. A job the new rules exclude is closed as `expired` (not `rejected`), subject to the mass-close rail of max(5, 50%) per source (`close_safety.sql:183-189`).
- **Risks / follow-up**:
  - Existing rejected rows carry no reason, so relevance rejections cannot be told apart from takedowns or refunds after the fact.
  - A learner that reads rejections needs a new read path: ingestion talks to the database only through RPCs `upsert_ingested_jobs` and `log_ingestion_run` with the service-role key.
  - No workflow creates rule-change pull requests or scores a PR against the eval set today.
  - Committing posting text for CI scoring conflicts with the stated choice not to commit third-party descriptions (`ingestion/eval/.gitignore:1-2`).
  - Schema changes must pass `scripts/check-migrations.sh` and `db/tests/`; `src/lib/database.types.ts` is maintained in the repo and would need matching updates.
