# Code Generation Plan: relevance filter feedback loop

## Summary

- Builds: a reason on every rejection, a command that turns "not relevant" rejections into eval labels, and a pull request check that blocks a worse filter
- Touches: two new migrations, the admin reject form, `ingestion/agentjobs_ingest/`, `ingestion/eval/`, one new GitHub workflow
- Tests: about 18 new tests (13 Python, 3 web, 2 database files), plus updates to existing tests
- Adds: 2 data-model elements no requirement asks for by name, `jobs.source_department` and `eval_postings.job_id`; see Assumptions

## Baseline

Measured on the unchanged tree with `python3 ingestion/eval/run_eval.py`: 83 scored postings, precision 43/45 (96%), recall 43/49 (88%). This already includes the uncommitted inference-infrastructure rule (FR5.1).

## Design decisions

1. **Reasons live on the job.** `jobs.rejection_reason` and `jobs.rejected_at`; the database function enforces them, so no caller can reject without a reason. The company blocklist writes no reason, so its takedowns never teach the filter.
2. **The classifier's input is recreated exactly.** Today the classifier sees the department plus the full text, but the job row has no department and holds a title cut to 140 characters and a description cut to 50,000. Ingestion will classify the cut title and description, and store the department, so the row holds what the classifier saw. Only postings over those limits can classify differently.
3. **A dedicated Postgres role reads the eval text.** `eval_reader` can select from `eval_postings` and nothing else, and is read-only. The migration creates it without a login; the owner sets its password outside git. An API key was rejected because Supabase's own keys either read nothing here or can do everything.
4. **The credential and the pull request's code are kept apart.** One workflow step holds the secret and downloads the text; the scoring step runs without it. The workflow uses `pull_request`, never `pull_request_target`, so forks get no secret and fail with a clear message.
5. **Text first, label second.** The collect command stores the posting text before writing the label, so an interrupted run never leaves a label without text.
6. **Nothing is applied to live services by this work.** The owner's steps are written down in `ingestion/eval/README.md`.

## Steps

### Setup

- [x] **Step 1.** Create the Python test environment, which git already ignores: `python3.12 -m venv ingestion/.venv`, then `ingestion/.venv/bin/pip install -e "ingestion[test]"`. Run the existing Python and web suites and record the starting result. No new runtime or test dependency is added.

### Database

- [x] **Step 2.** Add `supabase/migrations/20261227000000_rejection_reasons.sql` (FR1.1 to FR1.4, FR2.2):
  - `jobs.rejection_reason` text, nullable, limited to `not_relevant`, `spam`, `company_request`, `payment_or_dispute`, `other` (FR1.1, FR1.2)
  - `jobs.rejected_at` timestamptz, nullable (FR1.2)
  - a constraint that both are set together, and only on a rejected job (FR1.2)
  - `jobs.source_department` text, nullable (FR2.2, see Assumptions): empty string means the posting had no department, null means it was never recorded
  - `admin_update_job` replaced with a version taking `p_reason`: reject requires a valid reason and stamps the time, restore clears both, other actions are unchanged; service role only, as today
  - `upsert_ingested_jobs` replaced with the same signature, also saving `source_department`; every other rule in it stays as it is
  - no public read access to the new columns; existing rejected jobs keep a null reason (FR1.4)
- [x] **Step 3.** Add `supabase/migrations/20261227000100_eval_postings.sql` (FR2.1, FR2.4, NFR1):
  - table `eval_postings`: `id` text primary key (`provider:board:external_id`), `title` text, `body` text (FR2.1), `created_at` timestamptz, `job_id` uuid, nullable (FR2.4, see Assumptions)
  - row-level security on; all access removed from `anon` and `authenticated`; full access for `service_role`
  - role `eval_reader`, created only if missing, no login, read-only by default, with a statement timeout; select on `eval_postings` only, with a matching policy
- [x] **Step 4.** Database tests:
  - new `db/tests/70_rejection_reasons.test.sql`: reject without a reason or with an unknown one fails; reason and time are stored; restore clears both; a blocklist takedown stores no reason; the department is saved by ingestion; `anon` cannot read the new columns
  - new `db/tests/71_eval_postings.test.sql`: `eval_reader` reads the eval text, cannot write it, and has no access to any other public table or function; `anon` and `authenticated` cannot read it
  - update the reject calls in `db/tests/30_admin.test.sql` for the new required reason

### Ingestion

- [x] **Step 5.** Record the department and match the classifier input (FR2.2): add `source_department` to `NormalizedJob` in `models.py`, set it in `normalize.py`, and in `pipeline.py` classify the cut title and description. One shared helper builds the classifier input for ingestion and for the collect command, so they cannot drift apart.
- [x] **Step 6.** Update `ingestion/tests/test_pipeline.py`, `test_normalize.py` and `test_config_and_db.py` where the payload changes, and add one test that the input rebuilt from a stored row equals the input the classifier saw.

### Eval set and commands

- [x] **Step 7.** Add `ingestion/agentjobs_ingest/evalset.py` (FR3, FR4.1): read and write `labels.tsv`; refuse unknown labels and duplicate ids; score a classifier; compare two classifiers and two label files. Titles are cleaned of tabs and line breaks before they are written. A scored label with no stored text is an error that names the posting (FR3.4). `?` rows are not scored (FR4.3).
- [x] **Step 8.** Add eval storage access in `ingestion/agentjobs_ingest/evalstore.py`: with the service key, read `not_relevant` rejections of ingested jobs page by page, and read and write `eval_postings`; with the read-only credential, download the eval text through `psql`. The connection details go to `psql` through its environment, never its arguments. Errors never print the credential or posting text (NFR2).
- [x] **Step 9.** Add an `eval` command group to `cli.py`; `run` and `validate-config` keep working as they do:
  - `eval collect` (FR2): add each new `not_relevant` rejection once, as text and a `0` label; report a conflict and leave the label alone when it is `1`; list labels whose rejection was since restored or given another reason; finish with the score report. A `?` label becomes `0` and is listed. A rejection with no recorded department is listed as not added.
  - `eval score` (FR3.1): precision, recall and each wrong result with its title and reason, from a local text file
  - `eval fetch`: download the eval text to a local file with the read-only credential
  - `eval compare` (FR3.2, FR3.3, FR3.5): score the base and pull request classifiers on the pull request's labels, list labels added, removed or changed, and exit with an error when precision or recall drops. Exact fractions are compared, not rounded percentages.
  - `eval import` (FR4.1): the one-time upload of the existing `bodies.json` into `eval_postings`; it adds missing rows and overwrites nothing
- [x] **Step 10.** Remove `ingestion/eval/run_eval.py`, which `eval score` replaces. Keep `labels.tsv` in its current format and `bodies.json` as the ignored local copy, and check that every row in `labels.tsv` has text.
- [x] **Step 11.** Add `ingestion/tests/test_evalset.py` and `ingestion/tests/test_eval_cli.py`, with the requirement each test covers listed in `unit-test-instructions.md`.

### Labels and filter rules

- [x] **Step 12.** Apply the answer to Q1 to the labels (FR4.2 to FR4.4): read the stored text of every management and customer-facing posting, labelled or `?`; label it `1` when the posting is about LLM agents and `0` when it is not. Other `?` rows stay `?`. List every changed label, with its old and new value and a one-line reason, in `code-summary.md`.
- [x] **Step 13.** Score the current rules on the new labels, then update `classify.py` where FR4.2 makes them miss postings, such as partner, pre-sales, developer education and engineering manager titles (FR5.2). Keep the uncommitted inference-infrastructure rule and its tests (FR5.1). Fix a rule only where it describes a kind of role, never one posting. Neither precision nor recall may end lower than the current rules score on the new labels.
- [x] **Step 14.** Update `ingestion/tests/test_classify.py`: `test_partner_titles_are_excluded` contradicts the answer to Q1, so it changes to the new rule; add cases for the new accepted roles and for ordinary sales and support roles that must stay off. Record the before and after scores in `code-summary.md`.

### Admin console

- [x] **Step 15.** Read the form and server action guides in `node_modules/next/dist/docs/` first. Then add the list of reasons to `src/lib/admin/jobs.ts`; give the Reject form in `src/components/admin/job-actions.tsx` a required, labelled reason menu with no preselected choice; validate the reason in `src/app/admin/actions.ts` and pass it on; update `src/lib/database.types.ts`. The menu and button get `data-testid` attributes. Restore and the other actions look and work as they do today.
- [x] **Step 16.** Add `tests/unit/admin-reject.test.ts` and update the reject step in `tests/e2e/scenario.mjs` to choose a reason and check that it was stored.

### Pull request check and notes

- [x] **Step 17.** Add `.github/workflows/relevance-eval.yml` (FR3.2 to FR3.5, NFR1, NFR2, NFR4): runs on pull requests that touch the classifier, the labels, the eval code or the workflow itself; read-only repository permission; 5-minute limit; takes the base branch's `classify.py` and `labels.tsv` from the merge commit's first parent; fetches the text in a step holding `EVAL_DATABASE_URL`; compares in a step without it. When the base branch has no labels file yet, all labels are listed as added. The result also goes to the run's summary page, and the posting text is never uploaded.
- [x] **Step 18.** Add `ingestion/eval/README.md`: how to collect, score and change a rule, and the owner's one-time steps in order (apply the migrations, deploy the app, run ingestion once so departments are recorded, set the `eval_reader` password, run `eval import`, add the `EVAL_DATABASE_URL` repository secret). It says that the check cannot pass until those steps are done.
- [x] **Step 19.** Run the commands in `unit-test-instructions.md`, then the existing Python, web, type, lint and migration checks. Write `code-summary.md` and `traceability.json`.

## Traceability

There are no user stories in this work, so steps map to requirements.

| Requirement | Steps |
|---|---|
| FR1.1 to FR1.4 | 2, 4, 15, 16 |
| FR2.1 to FR2.5 | 2, 3, 5, 6, 8, 9, 11 |
| FR3.1 to FR3.5 | 7, 9, 11, 17 |
| FR4.1 | 9, 10 |
| FR4.2 to FR4.4 | 12 |
| FR5.1, FR5.2 | 13, 14 |
| NFR1 | 3, 4, 17 |
| NFR2 | 8, 11, 17 |
| NFR3 | 9, 11 |
| NFR4 | 17 |
| NFR5 | 9, 17: no step writes rules, merges or deploys |

## Assumptions

- `jobs.source_department` (Step 2): FR2.2 asks for the department in the stored text, but no requirement names a column. Without it, the text of a rejected job cannot be rebuilt.
- `eval_postings.job_id` (Step 3): FR2.4 asks for a report on restored rejections, but no requirement names a column. Without it, the command cannot tell its own labels from the ones made by hand.

## Points to know

- Between the migration and the app deploy, the old Reject button returns an error, because it sends no reason.
- A job rejected before ingestion has recorded its department cannot be collected. The one-time ingestion run in Step 18 closes that gap for live jobs.
- Accepting more roles (Step 13) adds jobs to the live board on the first daily run after the change is merged.
- `.gitignore`, `eslint.config.mjs`, `.gitattributes`, the main `README.md` and the AI-DLC files are not touched by this work.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "test-after",
  "source": "org",
  "ordering": "implement each applicable testable layer, then write and run that layer's tests.",
  "scope": "express",
  "test_strategy": "minimal",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    }
  ],
  "obligations": {
    "strategy": "minimal",
    "strategy_volume": [
      "One verifiable test per requirement at the narrowest effective level.",
      "At least one happy-path unit test per component.",
      "Unit tests are the default; a bugfix/security scope floor may require an integration or E2E regression when that is the narrowest level that reproduces the defect."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "test-after",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - implement.",
      "Data model / database behavior - write and run its tests after implementation.",
      "Repository / data access - implement.",
      "Repository / data access - write and run its tests after implementation.",
      "Business logic - implement.",
      "Business logic - write and run its tests after implementation.",
      "API / endpoint - implement.",
      "API / endpoint - write and run its tests after implementation.",
      "Frontend behavior - implement.",
      "Frontend behavior - write and run its tests after implementation.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:cff7d75ead70300a3346098ff62caa3129571437ff17d6c28091c2ae9e854e86",
  "contract_sha256": "sha256:8dc162b647d4a0393008077356256bc796702bc876b60dcef87cbd9e02362c9f"
}
```
