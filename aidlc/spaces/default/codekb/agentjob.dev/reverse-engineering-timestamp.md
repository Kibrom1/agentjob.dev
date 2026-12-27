# Reverse Engineering Timestamp

## Run Record

- Date: 2026-12-26
- Commit: dc0dc1cbb4d30e6127cb5009a02eb42cc4e1f32f

## Scope of Analysis

```yaml
scope_version: 1
kind: partial
intent: filter-feedback-loop
fingerprint: 6609c21c869c118307370b21f57c48f89f42d4a4
analyzed:
  paths:
    - ingestion/agentjobs_ingest/
    - ingestion/tests/
    - ingestion/eval/run_eval.py
    - ingestion/eval/labels.tsv
    - ingestion/eval/.gitignore
    - ingestion/pyproject.toml
    - ingestion/sources.yaml
    - supabase/migrations/
    - .github/workflows/
    - src/app/admin/
    - src/components/admin/
    - src/lib/admin/
    - src/lib/supabase/admin.ts
    - src/lib/ops/report.ts
    - src/proxy.ts
    - db/tests/30_admin.test.sql
    - scripts/test-db.sh
    - scripts/check-migrations.sh
    - tests/unit/migration-hygiene.test.ts
    - vercel.json
    - vercel-ignore-build.sh
    - package.json
    - README.md
  components:
    - Relevance classifier
    - Ingestion pipeline
    - Source adapters
    - Database client
    - Eval set
    - Database schema and RPCs
    - Admin console
    - CI and scheduled workflows
    - Ops reporting
shallow:
  paths:
    - src/
    - tests/
    - db/
    - supabase/
    - docs/
    - scripts/
```
