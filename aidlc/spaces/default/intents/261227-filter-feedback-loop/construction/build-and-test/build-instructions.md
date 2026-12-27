# Build Instructions

Run every command from the repository root.

## Prerequisites

- Node 20.9 or later, Python 3.12, Docker
- `psql`, for the database and browser tests. This machine has none, so this run used the one inside a `postgres:17` container.

## Install

```bash
npm ci
```

```bash
python3.12 -m venv ingestion/.venv
```

```bash
ingestion/.venv/bin/pip install -e "ingestion[test]"
```

The browser test also needs Chromium once: `npx playwright install chromium`.

## Environment

No live credential is needed. `scripts/test-e2e.sh` sets test values for every service and overrides `.env.local`. A plain `npm run build` reads `.env.local`, so it can read the live database.

## Build and verify

```bash
npm run typecheck
```

```bash
npm run lint
```

```bash
./scripts/check-migrations.sh
```

The browser test script runs the production build (`next build`) against test services, then drives it in Chromium. It needs Postgres on port 5432:

```bash
DATABASE_ADMIN_URL=postgres://postgres:postgres@localhost:5432/postgres ./scripts/test-e2e.sh
```

The database tests, including the ingestion contract test, need the Python environment's `bin` folder first on `PATH`:

```bash
PATH="$PWD/ingestion/.venv/bin:$PATH" RUN_INGEST_CONTRACT=1 DATABASE_ADMIN_URL=postgres://postgres:postgres@localhost:5432/postgres ./scripts/test-db.sh
```

Unit test commands are in `../code-generation/unit-test-instructions.md`.

## Troubleshooting

- **`Cannot find module '@vercel/analytics'`**: `node_modules` is older than `package-lock.json`. Run `npm ci`.
- **`psql is required`**: install the PostgreSQL client, or use the container commands in `unit-test-instructions.md`.
- **`No module named markdownify`**: the system Python is being used. Use `ingestion/.venv/bin/python`.
