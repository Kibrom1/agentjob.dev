# Deployment Log

## Release

| Item | Value |
|---|---|
| Change | Pull request 27, merged as `ece42e1` on 2026-12-28 at 02:26:02 UTC |
| Site | https://www.agenticroles.dev, on Vercel project `agentjob-dev` |
| Live at | 02:28:21 UTC, about 2 minutes after the merge |
| Database | Supabase project `supabase-bisque-leaf`, Postgres 17 |
| Approved by | The owner, who applied the migrations and asked for the merge |

## Steps

1. The live database was confirmed by its job count (about 212) after the folder was first linked to another project, `seo-meta-agent`. Nothing was applied to that project.
2. The first preview listed all 17 migrations, because the 15 older ones had no recorded history. A read-only check found all 41 functions and tables matching what those 15 create.
3. The history repair and push were rehearsed on a throwaway Postgres 17 database.
4. The owner recorded the 15 older migrations as applied. The next preview listed only the two new ones.
5. The owner applied `20261227000000_rejection_reasons.sql` and `20261227000100_eval_postings.sql`. Both finished without errors.
6. The pull request was merged and Vercel deployed it. All 5 CI jobs on `main` passed.
7. **Ingest jobs** was run by hand on GitHub (run 52209904823) and succeeded. The site went from 212 to 253 jobs: 41 added, none removed, as forecast.

Between steps 5 and 6, rejecting a job in the admin console could not work, because the old app sent no reason. The public site passed its smoke test during that time.

## Command changes to know about

Supabase CLI 3.8.0 differs from what this repository's README and runbooks describe:

- `db push` and `migration repair` use a local database unless `--remote` is given.
- `[inbucket]` in `supabase/config.toml` is now `[local_smtp]`. This is changed locally and not yet committed.

## Still to do

- Give `eval_reader` a password, run `eval import`, and add the `EVAL_DATABASE_URL` secret, as described in `ingestion/eval/README.md`.
- Reject one job in the admin console, to confirm the reason menu works on the live site.

## Rollback

| Problem | Action |
|---|---|
| The site is broken | In Vercel, promote the previous production deployment. The migrations can stay, but rejecting jobs will not work until the new app is live again. |
| The filter accepts the wrong jobs | Revert the filter change on `main`, because ingestion runs from there. The next ingestion closes the jobs it no longer accepts, within the mass-close limit. |
| The eval credential leaks | Run `alter role eval_reader with nologin;` and delete the `EVAL_DATABASE_URL` secret. |

After any rollback, run `SITE_URL=https://www.agenticroles.dev ./scripts/smoke-test.sh`.

## Security

The new `eval_reader` role cannot log in yet. It is granted read access to `eval_postings` only. The release also removed the default public permission to run `search_jobs`; the app's own roles keep it.
