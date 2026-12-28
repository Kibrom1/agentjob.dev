-- =============================================================================
-- Private posting text for the relevance eval set.
--
-- The labels live in git (ingestion/eval/labels.tsv); the posting text is other
-- companies' writing and the repository is public, so it lives here instead.
--
--   service_role   reads and writes it (the owner's `eval collect` / `eval import`).
--   eval_reader    reads it and nothing else (the pull request check).
--   everyone else  no access.
--
-- eval_reader is created WITHOUT a login. The owner enables it once, outside
-- git (see ingestion/eval/README.md). Roles are shared by every database in a
-- cluster, so creating it must be repeatable, and an existing role's login is
-- left alone.
-- =============================================================================

create table public.eval_postings (
  id         text primary key check (id ~ '^[a-z0-9]+:[a-z0-9][a-z0-9._-]*:[^[:space:]]+$'),
  title      text not null,
  body       text not null,
  created_at timestamptz not null default now(),
  job_id     uuid references public.jobs (id) on delete set null
);

comment on table public.eval_postings is
  'Posting text for the relevance eval set. Private: never expose it to clients or copy it into git.';
comment on column public.eval_postings.id is 'provider:board:external_id, matching ingestion/eval/labels.tsv.';
comment on column public.eval_postings.body is 'Exactly what the classifier read: department, line break, description.';
comment on column public.eval_postings.job_id is
  'Rejected job this row was collected from. Null for postings labelled by hand.';

do $$
begin
  if not exists (select 1 from pg_catalog.pg_roles where rolname = 'eval_reader') then
    create role eval_reader nologin noinherit;
  end if;
end;
$$;

-- Defence in depth: the grants below are what stop writes, not these settings,
-- because a session can change its own settings.
alter role eval_reader set default_transaction_read_only = on;
alter role eval_reader set statement_timeout = '30s';

alter table public.eval_postings enable row level security;

revoke all on public.eval_postings from public, anon, authenticated;
grant all on public.eval_postings to service_role;

-- 20260917000100 recreated search_jobs without removing Postgres's default grant
-- to every role, so eval_reader could run it. The named grants stay as they are.
revoke execute on function public.search_jobs(text, text, public.workplace_type, text, integer, integer, timestamptz)
  from public;
grant execute on function public.search_jobs(text, text, public.workplace_type, text, integer, integer, timestamptz)
  to anon, authenticated, service_role;

grant usage on schema public to eval_reader;
grant select on public.eval_postings to eval_reader;

create policy "eval_reader reads eval postings"
  on public.eval_postings for select
  to eval_reader
  using (true);
