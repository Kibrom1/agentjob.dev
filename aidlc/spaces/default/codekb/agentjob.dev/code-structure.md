# Code Structure

```
ingestion/agentjobs_ingest/  classify, pipeline, normalize, models, config, cli, http, supabase, sources/
ingestion/tests/             pytest suite and provider fixtures
ingestion/eval/              labels.tsv, run_eval.py, bodies.json (ignored); untracked
src/app/                     App Router pages, server actions, api/
src/app/admin/               admin console
src/components/              UI (admin/, post-job/)
src/lib/                     admin, digest, email, ops, posting, stripe, supabase
src/proxy.ts                 Basic auth for /admin
supabase/migrations/         15 SQL migrations
db/tests/                    SQL contract tests
tests/unit, tests/e2e        Vitest and Playwright
.github/workflows/           ci, ingest, scheduled tasks, AGP
```

## File Classification (ingestion)
| Class | Files |
|---|---|
| Service | `classify.py`, `pipeline.py`, `normalize.py` |
| Repository | `supabase.py` |
| Adapter | `sources/*.py`, `http.py` |
| Model | `models.py` |
| Configuration | `config.py`, `sources.yaml`, `pyproject.toml` |
| Controller | `cli.py`, `__main__.py` |

## Classifier Layout (`classify.py`)
| Lines | Content |
|---|---|
| 22-93 | title regexes and term lists |
| 95-121 | thresholds and inference-infrastructure constants |
| 124-164 | `Relevance`, `assess_relevance` |
| 167-215 | `CATEGORY_RULES`, `classify_category` |
| 218-254 | `TAG_RULES`, `extract_tags` |

## Code Patterns
Frozen dataclasses, dependency injection through protocols (`pipeline.Database`, `Fetcher`), regex rule tables, SQL RPCs with explicit grants, zod validation at server-action boundaries, forward-only timestamped migrations.
