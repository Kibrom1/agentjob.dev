# Alarms

Alerts go by email to the repository owner, who is the only contact. There is no second person to escalate to.

## To set up

| Alarm | Condition | Severity | First action |
|---|---|---|---|
| Site down | 2 failed `/api/health` checks in a row | SEV1 | Vercel deployment and Supabase status |
| Home page down | 2 failed checks of `/` in a row | SEV1 | Same |
| Downtime budget warning | 20 minutes of downtime in 30 days, below the 43 allowed | SEV3 | Review the causes |
| Vercel notifications | Failed production deployment or cron run | SEV2 | Vercel logs |
| Supabase notifications | Disk or egress threshold | SEV3 | Supabase project usage |

First check whether a monitor already exists, so it is not set up twice. The settings are in `docs/runbooks/monitoring.md`.

## Already in place

| Alarm | How it works |
|---|---|
| Failed daily ingestion | `ingest.yml` opens or updates an `ingest-failure` issue. Watch the repository for issues to get email |

## Planned as separate later work

A daily GitHub Actions check of `/api/ops/report` that fails on a `critical` flag. It needs `CRON_SECRET`, already a repository secret, and the site address. A failed scheduled run sends email. Nothing was changed for this now.

| Flag | Level |
|---|---|
| `no_live_jobs` | critical |
| `ingestion_failed`, `ingestion_close_skipped`, `ingestion_stale`, `digest_stuck` | warning |

## Noise to fix

The `Sonatype Guide - Agent P` workflow failed on each scheduled run seen from 2026-12-19 to 2026-12-28. It is unrelated to this release, and its cause was not investigated. Daily failure email makes real alerts easier to miss.

## Escalation and recovery

1. Read the alert and check the health endpoint again.
2. If a release caused it, follow the rollback in `../deployment-execution/deployment-log.md`.
3. Otherwise follow `docs/runbooks/monitoring.md` and `docs/runbooks/backup-rollback.md`.
4. If Vercel or Supabase is at fault, contact their support from the project dashboard.
