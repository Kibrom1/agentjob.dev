# Architecture

## System Overview
A Next.js app on Vercel and a Python ingestion CLI run by GitHub Actions share one Supabase Postgres database. They share no code. Business rules for writes live in SQL RPCs.

## Architectural Style
Modular monolith web app plus a scheduled batch job, database-centred.

## Component Relationships
```mermaid
flowchart LR
  Boards[ATS boards] --> Ingest[Ingestion pipeline]
  Ingest --> Classify[Relevance classifier]
  Ingest -->|upsert_ingested_jobs| DB[(Supabase Postgres)]
  Admin[Admin console] -->|admin_update_job| DB
  Web[Public web app] --> DB
  CI[CI and scheduled workflows] --> Ingest
  Eval[Eval set] --> Classify
```
Text fallback: ATS boards feed the ingestion pipeline, which filters with the classifier and writes through an RPC. The admin console and public app use the same database. GitHub Actions schedules ingestion. The eval set calls the classifier directly and is run by hand.

## Data Flow
Raw posting, then `assess_relevance(title, department + body)`, then `normalize`, then `upsert_ingested_jobs`. Postings the classifier excludes are dropped with no record.

## Interaction Diagrams

### Ingestion run
```mermaid
sequenceDiagram
  participant GA as GitHub Actions
  participant P as pipeline
  participant S as source adapter
  participant C as classifier
  participant DB as Postgres
  GA->>P: run --strict
  P->>S: fetch board
  S-->>P: postings
  P->>C: assess_relevance
  C-->>P: relevant, score, reason
  P->>DB: upsert_ingested_jobs
  P->>DB: log_ingestion_run
```
Text fallback: the daily run fetches each board, filters each posting, upserts the accepted ones, closes missing ones when the feed is clean, and logs the run.

### Admin rejection
```mermaid
sequenceDiagram
  participant A as Admin
  participant N as server action
  participant DB as Postgres
  A->>N: Reject (jobId, action)
  N->>DB: admin_update_job reject
  DB-->>N: status rejected
```
Text fallback: one click sets `status='rejected'`. No reason is captured. Later ingestion runs skip the row.

## Key Design Decisions
- Ingestion is idempotent on `(source_name, external_id)` and only updates `active` or `expired` rows, so rejection is permanent until Restore.
- Closing is guarded by clean-feed checks and a mass-close rail of max(5, 50%) per source.
- Classifier rules are code constants; a rule change ships by merging to the default branch.

## Improvement Opportunities (relevant to the active intent)
- Capture a rejection reason and timestamp at the moderation boundary.
- Separate relevance rejections from takedowns and refunds.
- Make the eval set runnable where rule changes are reviewed.
