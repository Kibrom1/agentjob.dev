# Technology Stack

| Layer | Technology |
|---|---|
| Web | Next.js 16.4.6 (App Router), React 19.3.0, Tailwind CSS 4.3.3, TypeScript 6.0.3 |
| Data | Supabase Postgres (CI uses PostgreSQL 17), RLS, SQL/plpgsql RPCs, pg_cron |
| Ingestion | Python >=3.11 (3.12 in workflows), setuptools |
| Payments, email | Stripe 22.6.2, Resend |
| Runtime | Node >=20.9.0 (`.nvmrc` for CI) |
| Hosting and scheduling | Vercel (app and crons), GitHub Actions (ingestion) |
| Tests and lint | pytest 9.1.1, respx 0.23.1, Vitest 5.0.0, Playwright 1.56.0, ESLint 9.39.5 |

The web app's Next.js version has breaking changes from common knowledge; `AGENTS.md` asks readers to consult `node_modules/next/dist/docs/` before writing web code.

No LLM or ML dependency is present. See `dependencies.md` for libraries.
