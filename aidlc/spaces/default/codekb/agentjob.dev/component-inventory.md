# Component Inventory

## Relevance classifier
`ingestion/agentjobs_ingest/classify.py`. Relevance, category and tags. Depends on the standard library only. Used by the pipeline, normalizer and eval set.

## Ingestion pipeline
`pipeline.py`, `normalize.py`, `models.py`, `cli.py`, `config.py`, `sources.yaml`. Orchestrates a run per source.

## Source adapters
`sources/` and `http.py`. Greenhouse, Lever, Ashby parsing, retries, pagination.

## Database client
`supabase.py`. Calls `upsert_ingested_jobs` and `log_ingestion_run` over PostgREST. It has no read operations.

## Eval set
`ingestion/eval/`. 106 labelled rows (49 positive, 34 negative, 23 borderline) and a precision/recall script. Untracked in git.

## Database schema and RPCs
`supabase/migrations/`. Tables: `categories`, `employers`, `jobs`, `subscribers`, `rate_limits`, `digest_runs`, `digest_deliveries`, `ingestion_runs`, `company_blocklist`, `employer_waitlist`.

## Admin console
`src/app/admin/`, `src/components/admin/`, `src/lib/admin/`, `src/proxy.ts`. Moderation and curated listings.

## CI and scheduled workflows
`.github/workflows/`, `vercel.json`.

## Public web app
`src/app/(board)`, `src/app/jobs`, related components. Skimmed only.

## Posting and payments
`src/app/post-a-job`, `src/lib/posting`, `src/lib/stripe`. Skimmed only.

## Digest and email
`src/lib/digest`, `src/lib/email`. Skimmed only.

## Ops reporting
`src/lib/ops/report.ts` (read) and `/api/ops/report`: flags from `admin_stats`.
