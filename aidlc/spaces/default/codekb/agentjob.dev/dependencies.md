# Dependencies

Versions are pinned exactly in both manifests.

## Web (`package.json`)
Runtime: next, react, react-dom, @supabase/supabase-js, stripe, zod, react-markdown, remark-gfm, remark-parse, unified, geist, server-only, @vercel/analytics.
Dev: typescript, eslint, eslint-config-next, vitest, playwright, pg, tailwindcss, postcss.

## Ingestion (`ingestion/pyproject.toml`)
Runtime: httpx 0.28.1, markdownify 1.2.3, PyYAML 6.0.3. Test: pytest, respx.

## Internal Dependencies
- `cli` uses `config`, `http`, `pipeline`, `sources`, `supabase`.
- `pipeline` uses `classify`, `normalize`, `models`, `http`, `supabase`.
- `normalize` uses `classify` (category and tags).
- `eval/run_eval.py` uses `classify` only.
- No circular imports observed in the ingestion package.

## Cross-Component Couplings
- `normalize.py` limits mirror CHECK constraints in the migrations.
- Category slugs in `classify.py` must match the `categories` table.
- `supabase.MAX_BATCH` mirrors the RPC cap of 2000.
- `src/lib/database.types.ts` mirrors the schema.

## External Services
Supabase, Stripe, Resend, Vercel, GitHub Actions, Sonatype Guide (AGP workflow), three ATS APIs.
