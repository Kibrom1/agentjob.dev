# Code Quality Assessment

| Area | Rating | Note |
|---|---|---|
| Naming, function size | good | small, clearly named units in ingestion |
| Error handling | good | fetch, database and logging failures are handled and reported |
| Test presence | good | pytest, Vitest, SQL contract tests, Playwright; no coverage measurement |
| Duplication, dead code | good | none notable in the code read |
| Linting | fair | ESLint and typecheck for web; nothing for Python |
| Documentation | good | README is slightly stale (6 migrations listed, 15 exist; no `eval/`) |

Ratings cover only the areas listed as analyzed in the timestamp file. Tests were not run.

## CI/CD
`ci.yml` runs on pull requests and `main`: app checks and build, launch placeholders, ingestion pytest and config validation, migration and SQL tests, e2e. It does not run the eval. `ingest.yml` runs daily at 11:15 UTC and opens an `ingest-failure` issue on failure. `vercel-ignore-build.sh` skips preview builds for ingestion-only changes.

## Technical Debt
| Item | Location |
|---|---|
| Rejection stores no reason, actor or dedicated timestamp | `supabase/migrations/20260916000200_admin_operations.sql:30-34` |
| `rejected` mixes admin moderation, takedown and refunds | `20261116000200_company_blocklist.sql:51-56`, README section 6 |
| Ingested rejected rows are retained indefinitely | `20261116000400_data_retention.sql:70-77` |
| Classifier decision and excluded postings are not recorded | `ingestion/agentjobs_ingest/pipeline.py:43-44` |
| Eval untracked; input file ignored; no baseline or pass/fail; missing id raises | `ingestion/eval/run_eval.py:23-40`, `ingestion/eval/.gitignore` |
| Uncommitted classifier rule and tests | `ingestion/agentjobs_ingest/classify.py:101-154`, `ingestion/tests/test_classify.py:148-166` |

## Security Notes
Service-role key is used by ingestion (from GitHub secrets) and server code only. Posting text is third-party, untrusted data: anything that derives rules or prompts from it must treat it as data.
