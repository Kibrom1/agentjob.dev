# Test Results

Run on 2026-12-27, on the finished working tree. Every command passed.

## Build

| Check | Command | Result |
|---|---|---|
| Install | `npm ci` | Passed; `package.json` and the lock file unchanged |
| Type check | `npm run typecheck` | Passed. The 2 earlier errors were a missing local install of `@vercel/analytics` |
| Lint | `npm run lint` | Passed |
| Production build | `next build`, inside `scripts/test-e2e.sh`, with test settings | Passed |
| Migrations | `./scripts/check-migrations.sh` | Passed, before the install; no migration changed since |
| Ingestion sources | `python -m agentjobs_ingest validate-config` | 8 sources OK |

## Tests

| Suite | Total | Passed | Failed | Skipped |
|---|---|---|---|---|
| Python, full suite | 178 | 177 | 0 | 1 |
| Python, database contract test (the one skipped above), run against Postgres 17 | 1 | 1 | 0 | 0 |
| Web unit tests, full suite (Node) | 258 | 258 | 0 | 0 |
| Database SQL test files, on Postgres 17 | 9 | 9 | 0 | 0 |
| Browser scenario, production build in Chromium through Playwright | 18 steps | 18 | 0 | 0 |

The two web test files for this work were also run on their own: 10 passed. The six Python files for this work are part of the full suite above.

The browser scenario rejects a job through the new menu, checks that no reason is chosen in advance, and checks that the reason and time are stored.

## Filter score

`eval compare` against the filter on `main`, on the 102 scored labels: PASSED.

| | `main` | This work |
|---|---|---|
| Precision | 46/48 = 95.8% | 52/54 = 96.3% |
| Recall | 46/57 = 80.7% | 52/57 = 91.2% |

Updated after approval: the owner had the AI Architect rule removed, and its three labels changed to `0`. With it, the filter scored 55/57 = 96.5% and 55/60 = 91.7%. On the 2,809 postings live on 2026-12-27, the filter adds 41 jobs to the 212 `main` accepts and removes none; with the rule it added 63.

## Pull request check, rehearsed

The steps of `relevance-eval.yml` were run by hand in a clean `python:3.12-slim` container, against a throwaway Postgres 17 holding all 106 postings.

| Step | Result |
|---|---|
| Install the package and `psql` | 4 s and 5 s |
| Download as `eval_reader`, with a password | 106 postings, under 1 s |
| Compare | PASSED, 1 s |
| Whole rehearsal | 10 s |
| Wrong password | Fails (exit 1) with a clear message and no credential |
| No secret, as on a fork | Fails (exit 2) with a clear message |

It was not run on GitHub itself. The encrypted connection through Supabase's pooler was not tested; the rehearsal used an unencrypted local connection.

## Coverage

No coverage floor applies to this scope, and coverage was not measured.

## Target Verification Matrix

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| NFR4 | `requirements.md` | Pull request check finishes in under 5 minutes | 10 s in a local rehearsal; the workflow stops itself at 5 minutes | Pull request check, rehearsed | build-and-test | Met |
| TC-1 | Testing Contract: existing suite stays green | No failures | 0 failures | Tests | build-and-test | Met |
| TC-2 | Testing Contract: one test per requirement, a happy path per component | 25 of 25 requirements covered | 25 of 25 | `cross-unit-traceability.md` | build-and-test | Met |
| FR3.3 | `requirements.md` | Precision and recall not below the base branch | Both higher | Filter score | build-and-test | Met |
| TC-3 | Testing Contract: tests run in CI before merge | Runs in CI | N/A | The plan runs no CI Pipeline. The project's existing CI runs these suites on pull requests | N/A | N/A |
