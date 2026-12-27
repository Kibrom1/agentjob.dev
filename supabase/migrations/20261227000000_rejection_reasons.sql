-- =============================================================================
-- Rejection reasons, so that "not relevant" rejections can teach the relevance
-- filter while spam, takedowns and disputes never do.
--
--   rejection_reason   why an admin rejected the job. Null on every other job,
--                      on jobs rejected before this migration, and on takedowns
--                      made by block_company().
--   rejected_at        when that happened. Set and cleared with the reason.
--   source_department  department of an ingested posting. The classifier reads
--                      it, so it is needed to rebuild the classifier's input.
--                      '' = the posting had none, null = never recorded.
--
-- admin_update_job gains p_reason, so the old 3-arg overload is dropped and
-- grants re-issued (as in 20261116000300). The function enforces the reason, so
-- no caller can reject without one: an app version that sends none gets 22023
-- on reject, and every other action keeps working for it.
--
-- anon/authenticated hold column-level SELECT on jobs (core schema), so the new
-- columns stay private without further revokes.
-- =============================================================================

alter table public.jobs
  add column rejection_reason text
    constraint jobs_rejection_reason_chk
      check (rejection_reason in ('not_relevant', 'spam', 'company_request', 'payment_or_dispute', 'other')),
  add column rejected_at timestamptz,
  add column source_department text,
  add constraint jobs_rejection_recorded_together_chk
    check ((rejection_reason is null) = (rejected_at is null)),
  add constraint jobs_rejection_needs_rejected_status_chk
    check (rejection_reason is null or status = 'rejected');

comment on column public.jobs.rejection_reason is
  'Why an admin rejected the job. Null for older rejections and company blocklist takedowns.';
comment on column public.jobs.rejected_at is 'When rejection_reason was given.';
comment on column public.jobs.source_department is
  'Department of the ingested posting, part of the relevance classifier input. Empty = none, null = never recorded.';

drop function public.admin_update_job(uuid, text, integer);

create function public.admin_update_job(
  p_job_id uuid,
  p_action text,
  p_days   integer default 30,
  p_reason text default null
)
returns public.jobs
language plpgsql
volatile
security invoker
set search_path = ''
as $$
declare
  v_job public.jobs;
begin
  if p_action not in ('reject', 'restore', 'extend', 'feature', 'unfeature') then
    raise exception 'Unknown admin action %', p_action using errcode = '22023';
  end if;
  if p_days is null or p_days not between 1 and 365 then
    raise exception 'Days must be between 1 and 365' using errcode = '22023';
  end if;
  if p_action = 'reject' and (
    p_reason is null
    or p_reason not in ('not_relevant', 'spam', 'company_request', 'payment_or_dispute', 'other')
  ) then
    raise exception 'Rejecting a job requires a valid reason' using errcode = '22023';
  end if;

  select * into v_job from public.jobs where id = p_job_id for update;
  if not found then
    raise exception 'Job % not found', p_job_id using errcode = 'P0002';
  end if;

  case p_action
    when 'reject' then
      update public.jobs
         set status           = 'rejected',
             is_featured      = false,
             rejection_reason = p_reason,
             rejected_at      = now()
       where id = p_job_id
      returning * into v_job;

    when 'restore' then
      if v_job.status not in ('rejected', 'expired') then
        raise exception 'Only rejected or expired jobs can be restored (job is %)', v_job.status using errcode = '22023';
      end if;
      update public.jobs
         set status           = 'active',
             published_at     = coalesce(published_at, now()),
             expires_at       = greatest(coalesce(expires_at, now()), now()) + make_interval(days => p_days),
             rejection_reason = null,
             rejected_at      = null
       where id = p_job_id
      returning * into v_job;

    when 'extend' then
      if v_job.status <> 'active' then
        raise exception 'Only active jobs can be extended (job is %)', v_job.status using errcode = '22023';
      end if;
      update public.jobs
         set expires_at     = greatest(expires_at, now()) + make_interval(days => p_days),
             featured_until = case when is_featured then greatest(featured_until, now()) + make_interval(days => p_days) end
       where id = p_job_id
      returning * into v_job;

    when 'feature' then
      if v_job.status <> 'active' then
        raise exception 'Only active jobs can be featured (job is %)', v_job.status using errcode = '22023';
      end if;
      update public.jobs
         set is_featured    = true,
             featured_until = least(expires_at, now() + make_interval(days => p_days))
       where id = p_job_id
      returning * into v_job;

    when 'unfeature' then
      update public.jobs
         set is_featured = false
       where id = p_job_id
      returning * into v_job;
  end case;

  return v_job;
end;
$$;

revoke execute on function public.admin_update_job(uuid, text, integer, text) from public, anon, authenticated;
grant execute on function public.admin_update_job(uuid, text, integer, text) to service_role;

-- Same signature and rules as 20261116000300; the only change is that
-- source_department is saved. CREATE OR REPLACE keeps the existing grants.
create or replace function public.upsert_ingested_jobs(
  p_source_name   text,
  p_jobs          jsonb,
  p_close_missing boolean default false,
  p_allow_empty   boolean default false,
  p_force_close   boolean default false,
  p_keep_ids      text[] default '{}',
  p_fetched_count integer default 0
)
returns jsonb
language plpgsql
volatile
security invoker
set search_path = ''
as $$
declare
  v_item      jsonb;
  v_ext       text;
  v_ids       text[] := '{}';
  v_inserted  integer := 0;
  v_updated   integer := 0;
  v_skipped   integer := 0;
  v_failed    integer := 0;
  v_closed    integer := 0;
  v_blocked   integer := 0;
  v_keep      text[];
  v_would_close integer := 0;
  v_active    integer := 0;
  v_close_skipped integer := 0;
  v_errors    jsonb := '[]'::jsonb;
  v_is_insert boolean;
  v_published timestamptz;
begin
  if p_source_name is null
     or char_length(p_source_name) > 80
     or p_source_name !~ '^[a-z0-9]+:[a-z0-9][a-z0-9._-]*$' then
    raise exception 'source_name must look like "provider:board", got %', p_source_name using errcode = '22023';
  end if;
  if jsonb_typeof(p_jobs) is distinct from 'array' then
    raise exception 'jobs payload must be a JSON array' using errcode = '22023';
  end if;
  if jsonb_array_length(p_jobs) > 2000 then
    raise exception 'at most 2000 jobs per call' using errcode = '22023';
  end if;

  for v_item in select value from jsonb_array_elements(p_jobs) loop
    v_ext := nullif(btrim(v_item ->> 'external_id'), '');
    if v_ext is null then
      v_failed := v_failed + 1;
      if jsonb_array_length(v_errors) < 50 then
        v_errors := v_errors || jsonb_build_object('external_id', null, 'code', '22023', 'message', 'missing external_id');
      end if;
      continue;
    end if;
    -- Takedown: companies on the blocklist are never (re-)ingested.
    if exists (
      select 1 from public.company_blocklist b
       where b.company_key = lower(btrim(v_item ->> 'company'))
    ) then
      v_blocked := v_blocked + 1;
      continue;
    end if;

    v_ids := v_ids || v_ext;

    begin
      v_published := least(coalesce((v_item ->> 'published_at')::timestamptz, now()), now());

      insert into public.jobs (
        status, source, source_name, external_id, title, company, company_logo_url,
        company_url, location, workplace_type, job_type, category_slug, tags,
        description, apply_url, salary_min, salary_max, salary_currency,
        published_at, expires_at, source_department
      )
      values (
        'active',
        'ingested',
        p_source_name,
        v_ext,
        v_item ->> 'title',
        v_item ->> 'company',
        nullif(v_item ->> 'company_logo_url', ''),
        nullif(v_item ->> 'company_url', ''),
        v_item ->> 'location',
        (v_item ->> 'workplace_type')::public.workplace_type,
        coalesce((v_item ->> 'job_type')::public.job_type, 'full_time'),
        v_item ->> 'category_slug',
        coalesce(array(select jsonb_array_elements_text(coalesce(v_item -> 'tags', '[]'::jsonb))), '{}'),
        v_item ->> 'description',
        v_item ->> 'apply_url',
        (v_item ->> 'salary_min')::integer,
        (v_item ->> 'salary_max')::integer,
        coalesce(nullif(v_item ->> 'salary_currency', ''), 'USD'),
        v_published,
        now() + interval '30 days',
        v_item ->> 'source_department'
      )
      on conflict (source_name, external_id) where external_id is not null
      do update set
        status            = 'active',
        title             = excluded.title,
        company           = excluded.company,
        company_logo_url  = coalesce(excluded.company_logo_url, public.jobs.company_logo_url),
        company_url       = coalesce(excluded.company_url, public.jobs.company_url),
        location          = excluded.location,
        workplace_type    = excluded.workplace_type,
        job_type          = excluded.job_type,
        category_slug     = excluded.category_slug,
        tags              = excluded.tags,
        description       = excluded.description,
        apply_url         = excluded.apply_url,
        salary_min        = excluded.salary_min,
        salary_max        = excluded.salary_max,
        salary_currency   = excluded.salary_currency,
        expires_at        = greatest(public.jobs.expires_at, excluded.expires_at),
        -- Not coalesced: the department must belong to the title and description
        -- saved by this same call.
        source_department = excluded.source_department
      where public.jobs.status in ('active', 'expired')
      returning (xmax = 0) into v_is_insert;

      if not found then
        v_skipped := v_skipped + 1;
      elsif v_is_insert then
        v_inserted := v_inserted + 1;
      else
        v_updated := v_updated + 1;
      end if;
    exception when others then
      v_failed := v_failed + 1;
      if jsonb_array_length(v_errors) < 50 then
        v_errors := v_errors || jsonb_build_object('external_id', v_ext, 'code', sqlstate, 'message', sqlerrm);
      end if;
    end;
  end loop;

  if coalesce(p_close_missing, false) then
    -- An empty keep-set closes every live job for the source. That is only
    -- legitimate when the caller explicitly says the feed was fetched (it had
    -- postings) but none of them is relevant any more: p_allow_empty plus a
    -- positive p_fetched_count. A failed or genuinely empty fetch never closes.
    if cardinality(v_ids) = 0 and v_blocked = 0 then
      if not coalesce(p_allow_empty, false) then
        raise exception 'Refusing to close every job for % from an empty feed', p_source_name using errcode = '22023';
      end if;
      if coalesce(p_fetched_count, 0) <= 0 then
        raise exception 'p_allow_empty requires p_fetched_count > 0 for %', p_source_name using errcode = '22023';
      end if;
    end if;

    -- Ids the caller could not process this run (e.g. the normalizer rejected a
    -- posting that is still listed upstream) are "unknown", not "gone".
    v_keep := v_ids || coalesce(p_keep_ids, '{}');

    select count(*) filter (where external_id <> all (v_keep)), count(*)
      into v_would_close, v_active
      from public.jobs
     where source = 'ingested'
       and source_name = p_source_name
       and status = 'active';

    -- Mass-close rail: closing more than max(5, 50% of the source's live jobs)
    -- in one run is treated as a probable truncated/glitched feed and skipped
    -- unless the caller passes p_force_close. Reported as close_skipped.
    if v_would_close > greatest(5, v_active / 2) and not coalesce(p_force_close, false) then
      v_close_skipped := v_would_close;
      raise warning 'close skipped for %: would close % of % live jobs (limit max(5, 50%%)); pass p_force_close to override',
        p_source_name, v_would_close, v_active;
    elsif v_would_close > 0 then
      update public.jobs
         set status = 'expired',
             is_featured = false
       where source = 'ingested'
         and source_name = p_source_name
         and status = 'active'
         and external_id <> all (v_keep);
      get diagnostics v_closed = row_count;
    end if;
  end if;

  return jsonb_build_object(
    'source_name', p_source_name,
    'received', jsonb_array_length(p_jobs),
    'inserted', v_inserted,
    'updated', v_updated,
    'skipped', v_skipped,
    'failed', v_failed,
    'closed', v_closed,
    'close_skipped', v_close_skipped,
    'blocked', v_blocked,
    'errors', v_errors
  );
end;
$$;
