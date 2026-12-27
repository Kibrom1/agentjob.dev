# Code Summary: relevance filter feedback loop

## What was built

An admin now gives a reason for every rejection. One command turns "not relevant" rejections into eval labels, and a pull request check fails when a change makes the filter worse. A person still writes every rule and merges it.

Nothing was committed, pushed, deployed or applied to a live service.

## Files

**Database**
- New: `supabase/migrations/20261227000000_rejection_reasons.sql`, `supabase/migrations/20261227000100_eval_postings.sql`
- New tests: `db/tests/70_rejection_reasons.test.sql`, `db/tests/71_eval_postings.test.sql`
- Changed: `db/tests/30_admin.test.sql`

**Ingestion**
- New: `ingestion/agentjobs_ingest/evalset.py`, `ingestion/agentjobs_ingest/evalstore.py`, `ingestion/eval/README.md`
- Changed: `classify.py`, `cli.py`, `models.py`, `normalize.py` and `pipeline.py` in `ingestion/agentjobs_ingest/`; `ingestion/eval/labels.tsv`
- New tests: `ingestion/tests/test_evalset.py`, `ingestion/tests/test_eval_cli.py`
- Changed tests: `test_classify.py`, `test_config_and_db.py`, `test_normalize.py` and `test_pipeline.py` in `ingestion/tests/`
- Deleted: `ingestion/eval/run_eval.py`, replaced by `eval score`. It was never committed, so git has no copy.

**Web**
- Changed: `src/lib/admin/jobs.ts`, `src/app/admin/actions.ts`, `src/components/admin/job-actions.tsx`, `src/lib/database.types.ts`, `tests/e2e/scenario.mjs`
- New test: `tests/unit/admin-reject.test.ts`

**Pull request check**
- New: `.github/workflows/relevance-eval.yml`

## Key decisions

- The database function enforces the rejection reason, so no caller can skip it.
- Ingestion and the collect command build the classifier's input with one shared helper, so they cannot drift apart.
- Only the download step of the check holds the database credential. The scoring step runs without it.
- "About LLM agents" means agents are part of the product or the work described, not only the company description. A role about LLM applications that never mentions agents is labelled `0`.
- `eval collect` merges downloaded text into the local `bodies.json`, because that file is the only copy until `eval import` has run.

**Filter rules changed**
- Partner engineering, pre-sales engineer and architect, and plural titles are no longer shut out by title.
- A technical posting qualifies with two different agent terms and "agent" or "agentic" at least 8 times.
- The inference-infrastructure rule that was already in progress is kept, and does not apply to sales titles.

## Scores

| | Precision | Recall |
|---|---|---|
| Rules before this work, old labels (83 postings) | 43/45 = 95.6% | 43/49 = 87.8% |
| Rules before this work, new labels (102 postings) | 49/51 = 96.1% | 49/57 = 86.0% |
| Updated rules, new labels (102 postings) | 52/54 = 96.3% | 52/57 = 91.2% |

"Before this work" includes the uncommitted inference rule. `main` does not have it: there, the new labels score 46/48 = 95.8% and 46/57 = 80.7%, and the pull request check compares against that.

The scores are optimistic. Claude wrote the labels and the rules, and the rules were scored on the same postings they were written against.

Still wrong: two accepted postings that do not belong (Senior Software Engineer, Full-stack; Research Scientist, Life Sciences) and five missed (Software Engineer, Foundations Search; Engineering Manager, Claude Platform; Principal Software Engineer, Productivity; Infrastructure Software Engineer, Enterprise GenAI; Research Engineer / Research Scientist, Post Training, Memory).

## Labels changed

20 rows. The set now has 57 rows labelled `1`, 45 labelled `0` and 4 left `?`.

| id | Title | Old | New | Reason |
|---|---|---|---|---|
| greenhouse:databricks:8979890002 | Sr. Manager, Field Engineering - CustomerLake | 0 | 1 | Leads the team that deploys an agent-based product. Close call |
| ashby:openai:a02f6f9c-2006-41db-b9b3-04654f8dfd5a | Engineering Manager, Guardian | ? | 1 | Team builds oversight systems for AI agents |
| ashby:openai:b8fbe6d1-6363-4366-8484-de32cf4d1410 | Applied AI Architect | ? | 0 | General AI pre-sales; agents mentioned twice. First labelled 1, changed at the owner's request |
| ashby:openai:e665817a-bf86-4208-8cf3-c1754c28b401 | Applied AI Architect | ? | 0 | Same role, another location |
| ashby:openai:be87a51f-067f-499c-a4df-97c145946ae6 | Applied AI Architect | ? | 0 | Same role, another location |
| greenhouse:databricks:8927382002 | Sr. Specialist Solutions Architect | ? | 1 | Designs and evaluates agent systems with customers |
| ashby:openai:3387b210-e788-4d36-b284-be9fa26b3080 | Manager, Cyber - Applied AI Architect EMEA | ? | 1 | Leads and builds agent workflows for security teams |
| ashby:openai:8ac9a248-4069-45cc-a00e-82f22f1e7ed2 | Manager, Cyber - Applied AI Architect | ? | 1 | Same role, another location |
| ashby:openai:b46ffd99-f9f2-440c-ac13-448eb7911ad6 | Applied AI Architect, Cyber | ? | 1 | Prototypes agents and tool calling with customers |
| ashby:openai:f9c0b8a4-d62f-417d-9650-9cb36dd18ed2 | Applied AI Architect, Cyber \| Korea | ? | 1 | Same work in Korea |
| greenhouse:anthropic:5311465008 | Developer Education Lead, Claude Platform | ? | 1 | Teaches agent development, tool use and MCP |
| greenhouse:anthropic:5406982008 | Applied AI Architect, Startups | ? | 0 | LLM application pre-sales; agents never mentioned |
| greenhouse:anthropic:5455618008 | Applied AI Architect, Public Sector (State & Local Government) | ? | 0 | LLM pre-sales; agents never mentioned |
| ashby:openai:71e7252f-abb1-4b74-8e69-318413042357 | Applied AI Engineer, Startups | ? | 0 | Generative AI API advice; agents never mentioned |
| ashby:openai:9635775d-18fa-47bb-9ede-9a4137618de0 | Partner Applied AI Engineer, AWS | ? | 0 | Generative AI partner work; agents never mentioned |
| greenhouse:anthropic:5439499008 | Applied AI Architects, Partner | ? | 0 | Partner pre-sales; agents never mentioned |
| greenhouse:anthropic:5432554008 | Applied AI Architects, Partner | ? | 0 | Same role, another language requirement |
| greenhouse:databricks:7872746002 | Staff Backline Engineer – ML/AI | ? | 0 | ML platform support; agents only in the company description |
| greenhouse:databricks:8980150002 | Forward Deployed Engineer- Toronto, CA | ? | 0 | Data and AI delivery; agents only in the company description |
| greenhouse:databricks:8934111002 | Forward Deployed Engineer | ? | 0 | Full-stack data apps; agents only in the company description |

## Test coverage summary

| Check | Result |
|---|---|
| Python, full suite | 177 passed, 1 skipped (`test_db_contract.py` needs a database) |
| Web, full suite | 258 passed in 29 files |
| Database, all SQL test files on a throwaway Postgres 17 | 9 of 9 passed |
| Lint and migration checks | Clean |
| Type check | Fails with 2 errors: `@vercel/analytics` is in `package.json` but not installed on this machine. The files are not part of this work |

No line-coverage floor applies to this scope, and coverage was not measured.

## Not run

- `scripts/test-e2e.sh`, including the changed reject step in `tests/e2e/scenario.mjs`: it needs `psql` on this machine and a production build.
- `.github/workflows/relevance-eval.yml`: it runs only on GitHub, after the owner's one-time setup. The comparison itself was run locally. The 5-minute limit is set but no real run has been timed.
- Password login as `eval_reader`: the test container accepts local connections without one.

## Deviations from the plan

- `20261227000100_eval_postings.sql` also removes the default public permission to run `search_jobs`, because `eval_reader` would have inherited it. The web app's roles keep access.
- Steps 5 to 18 were ticked together at the end, not one by one.
- For part of the build, a second chat was working on the same files. The finished files were tested together after it stopped writing.

## Points for the owner

- Six labels marked "agents never mentioned" are a judgement. If LLM application roles belong on the board, both the labels and the rules need to change.
- A rule accepting general "AI Architect" roles was removed at the owner's request after the build. It would have added 22 near-identical pre-sales jobs.
- The new check fails until the one-time steps in `ingestion/eval/README.md` are done, including on the pull request that adds it. `eval import` must run before the first `eval collect`; otherwise collect saves new labels and then stops with an error instead of a score.
- Anyone who can push a branch could reach the check's credential. It can only read the eval text.
