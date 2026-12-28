# Log and Data Queries

The SQL is read-only. Run it in the Supabase SQL editor.

## Ingestion runs in the last 7 days

```sql
select source_name, status, fetched, relevant, inserted, closed, error, finished_at
from public.ingestion_runs
where finished_at > now() - interval '7 days'
order by finished_at desc;
```

## Rejections by reason in the last 30 days

```sql
select rejection_reason, count(*)
from public.jobs
where rejected_at > now() - interval '30 days'
group by rejection_reason
order by count(*) desc;
```

## Share of new ingested jobs rejected as not relevant

```sql
select count(*) filter (where rejection_reason = 'not_relevant') as not_relevant,
       count(*) as ingested
from public.jobs
where source = 'ingested' and created_at > now() - interval '30 days';
```

This counts only jobs someone has reviewed, so it understates the problem.

## Application errors

In the Vercel logs, search for:

| Text | Meaning |
|---|---|
| `[admin] update failed` | An admin action, including reject, failed |
| `[health] database check threw` | The database call failed |
| `[api/jobs/recent] search_jobs failed` | The job list failed |
| `[stripe-webhook]` | A payment event problem |
| `[ops-report] failed` | The ops report failed |

## Retention

`ingestion_runs` rows are deleted after 90 days. How long Vercel keeps logs depends on the plan and was not checked.
