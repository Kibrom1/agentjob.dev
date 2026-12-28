# Unit Test Instructions: relevance filter feedback loop

Strategy: Minimal. One test per requirement, at least one happy-path test per component, existing tests stay green. Method: test-after, layer by layer.

## Setup

Run every command from the repository root. The Python environment is created once, in a folder git ignores:

```bash
python3.12 -m venv ingestion/.venv
```

```bash
ingestion/.venv/bin/pip install -e "ingestion[test]"
```

The web tests use the installed `node_modules` and the existing `vitest.config.mts`. The database tests need Docker, because this machine has no `psql`. No test needs a live service or a real credential.

## Commands for this work

Python:

```bash
ingestion/.venv/bin/python -m pytest -c ingestion/pyproject.toml --rootdir ingestion ingestion/tests/test_evalset.py ingestion/tests/test_eval_cli.py ingestion/tests/test_classify.py ingestion/tests/test_pipeline.py ingestion/tests/test_normalize.py ingestion/tests/test_config_and_db.py
```

Web:

```bash
npx vitest run tests/unit/admin-reject.test.ts tests/unit/migration-hygiene.test.ts
```

Database. The migrations only work as a full sequence, so this script builds a throwaway database and runs every SQL test file. Start the container, run the tests, then remove the container:

```bash
docker run -d --name agentjobs-eval-dbtest -e POSTGRES_PASSWORD=postgres -v "$PWD":/repo:ro postgres:17
```

```bash
docker exec agentjobs-eval-dbtest bash -c "until pg_isready -U postgres -h localhost; do sleep 1; done; apt-get update -qq && apt-get install -y -qq python3 && DATABASE_ADMIN_URL=postgres://postgres:postgres@localhost:5432/postgres /repo/scripts/test-db.sh"
```

```bash
docker rm -f agentjobs-eval-dbtest
```

## What each test covers

| Test | Requirement |
|---|---|
| `db/tests/70_rejection_reasons.test.sql`: a reason is required, stored with the time, cleared by restore; takedowns and older rejections have none; the department is saved | FR1.1 to FR1.4, FR2.2 |
| `db/tests/71_eval_postings.test.sql`: `eval_reader` reads only the eval text and cannot write | NFR1 |
| `admin-reject.test.ts`: reject passes the reason on; reject with a missing or unknown reason never reaches the database; restore works without one | FR1.1 |
| `test_pipeline.py`: input rebuilt from a stored row equals what the classifier saw | FR2.2 |
| `test_eval_cli.py`: collect adds text, then a `0` label, then prints the score | FR2.1, FR2.5 |
| `test_eval_cli.py`: a second collect adds nothing | NFR3 |
| `test_eval_cli.py`: a rejection of a posting labelled `1` is a conflict and leaves the file unchanged | FR2.3 |
| `test_eval_cli.py`: a restored rejection is reported and its label is left alone | FR2.4 |
| `test_eval_cli.py`: a rejection with no recorded department is listed, not added | FR2.2 |
| `test_eval_cli.py`: a failed fetch exits with an error and prints neither the credential nor posting text | FR3.4, NFR2 |
| `test_evalset.py`: the score report shows precision, recall, and each wrong title with its reason | FR3.1 |
| `test_evalset.py`: compare fails when precision drops, fails when recall drops, passes when equal | FR3.2, FR3.3 |
| `test_evalset.py`: a scored label without text is an error; a `?` label without text is not | FR3.4, FR4.3 |
| `test_evalset.py`: added, removed and changed labels are listed | FR3.5 |
| `test_evalset.py`: the real `labels.tsv` parses, with no duplicate ids or unknown labels | FR4.1 |
| `test_classify.py`: inference-infrastructure cases still pass; newly accepted roles pass; ordinary sales and support roles stay off | FR4.2, FR5.1, FR5.2 |

FR4.4 (the list of changed labels) and the before and after scores in FR5.2 are checked by reading `code-summary.md`. NFR4 (under 5 minutes) is enforced by the workflow's time limit and can only be measured on GitHub. NFR5 is checked by review: the workflow has read-only permission.

## Expected coverage targets

No line-coverage floor applies to this scope. Every requirement above has its test, and the existing suites stay green.

## Mocking and stubbing

- Supabase HTTP calls: `respx`, as in `test_config_and_db.py`.
- `psql`: replace the subprocess call with a stub; assert that the credential is in the environment passed to it and not in its arguments.
- Classifiers in compare tests: small stand-in `classify.py` files in a temporary folder.
- Web action: mock `assertAdmin`, the admin database client, `next/cache` and `next/navigation`.

## Test data

Use invented postings and `.example` addresses only. Never copy text from `bodies.json` into a test, a fixture or an output. Tests write label files only in pytest's temporary folder. The database tests roll back and run in a database that is dropped afterwards.
