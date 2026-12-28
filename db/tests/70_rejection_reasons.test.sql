-- Contract tests for rejection reasons and the ingested department.
-- Runs in a single rolled-back transaction.
\set ON_ERROR_STOP on
\set QUIET on

begin;

create schema test_helpers;
grant usage on schema test_helpers to anon, authenticated, service_role;

create procedure test_helpers.expect_error(p_sql text, p_sqlstate text)
language plpgsql
as $$
begin
  begin
    execute p_sql;
  exception when others then
    if sqlstate <> p_sqlstate then
      raise exception 'expected SQLSTATE %, got % (%) for: %', p_sqlstate, sqlstate, sqlerrm, p_sql;
    end if;
    return;
  end;
  raise exception 'expected SQLSTATE % but statement succeeded: %', p_sqlstate, p_sql;
end;
$$;

create function test_helpers.assert(p_condition boolean, p_message text)
returns void
language plpgsql
as $$
begin
  if p_condition is not true then
    raise exception 'assertion failed: %', p_message;
  end if;
end;
$$;

grant execute on procedure test_helpers.expect_error(text, text) to anon, authenticated, service_role;
grant execute on function test_helpers.assert(boolean, text) to anon, authenticated, service_role;

create function test_helpers.posting(p_external_id text, p_company text default 'Orbit Labs')
returns jsonb
language sql
as $$
  select jsonb_build_object(
    'external_id', p_external_id,
    'title', 'Agent Platform Engineer ' || p_external_id,
    'company', p_company,
    'location', 'Remote (EU)',
    'workplace_type', 'remote',
    'job_type', 'full_time',
    'category_slug', 'agent-platform',
    'tags', jsonb_build_array('LangGraph'),
    'description', repeat('Design the runtime our agents execute on, end to end. ', 3),
    'apply_url', 'https://orbit.example/careers/' || p_external_id
  );
$$;
grant execute on function test_helpers.posting(text, text) to anon, authenticated, service_role;

create function test_helpers.job(p_external_id text)
returns public.jobs
language sql
as $$ select * from public.jobs where source_name = 'greenhouse:orbit' and external_id = p_external_id; $$;
grant execute on function test_helpers.job(text) to anon, authenticated, service_role;

do $$
declare
  v_job public.jobs;
  v_id  uuid;
  v_reason text;
begin
  set local role service_role;

  -- Ingestion saves the department: given, empty, and not sent at all.
  perform public.upsert_ingested_jobs('greenhouse:orbit', jsonb_build_array(
    test_helpers.posting('dept') || '{"source_department":"Applied Research"}',
    test_helpers.posting('none') || '{"source_department":""}',
    test_helpers.posting('old')
  ));
  perform test_helpers.assert((test_helpers.job('dept')).source_department = 'Applied Research', 'department is saved');
  perform test_helpers.assert((test_helpers.job('none')).source_department = '', 'an empty department stays distinct from unknown');
  perform test_helpers.assert((test_helpers.job('old')).source_department is null, 'a department that was not sent is unknown');
  perform public.upsert_ingested_jobs('greenhouse:orbit', jsonb_build_array(
    test_helpers.posting('old') || '{"source_department":"Platform"}'
  ));
  perform test_helpers.assert((test_helpers.job('old')).source_department = 'Platform', 're-ingestion records the department');

  -- Reject needs a known reason; a refused reject changes nothing.
  v_id := (test_helpers.job('dept')).id;
  call test_helpers.expect_error(format($f$select public.admin_update_job(%L, 'reject')$f$, v_id), '22023');
  call test_helpers.expect_error(format($f$select public.admin_update_job(%L, 'reject', p_reason => 'boring')$f$, v_id), '22023');
  call test_helpers.expect_error(format($f$select public.admin_update_job(%L, 'reject', p_reason => '')$f$, v_id), '22023');
  perform test_helpers.assert((test_helpers.job('dept')).status = 'active', 'refused rejections leave the job live');

  -- Every reason is accepted and stored with the time; restore clears both.
  foreach v_reason in array array['not_relevant', 'spam', 'company_request', 'payment_or_dispute', 'other'] loop
    v_job := public.admin_update_job(v_id, 'reject', p_reason => v_reason);
    perform test_helpers.assert(
      v_job.status = 'rejected' and v_job.rejection_reason = v_reason and v_job.rejected_at = now(),
      format('reason %s stored with the time', v_reason)
    );
    v_job := public.admin_update_job(v_id, 'restore');
    perform test_helpers.assert(
      v_job.status = 'active' and v_job.rejection_reason is null and v_job.rejected_at is null,
      'restore clears the reason and the time'
    );
  end loop;

  -- A takedown is a rejection without a reason.
  perform public.upsert_ingested_jobs('greenhouse:orbit', jsonb_build_array(test_helpers.posting('gone', 'Removed Inc')));
  perform public.block_company('Removed Inc', 'takedown request');
  v_job := test_helpers.job('gone');
  perform test_helpers.assert(
    v_job.status = 'rejected' and v_job.rejection_reason is null and v_job.rejected_at is null,
    'a blocklist takedown stores no reason'
  );

  -- The table refuses half-recorded or misplaced reasons from any writer.
  call test_helpers.expect_error(format($f$update public.jobs set rejection_reason = 'spam', rejected_at = now() where id = %L$f$, v_id), '23514');
  call test_helpers.expect_error(format($f$update public.jobs set rejection_reason = 'spam' where id = %L$f$, v_job.id), '23514');
  call test_helpers.expect_error(format($f$update public.jobs set rejected_at = now() where id = %L$f$, v_job.id), '23514');
  call test_helpers.expect_error(format($f$update public.jobs set rejection_reason = 'boring', rejected_at = now() where id = %L$f$, v_job.id), '23514');

  reset role;
end;
$$;

-- Clients cannot read the new columns, not even on a live job.
do $$
declare
  v_role   text;
  v_column text;
begin
  foreach v_role in array array['anon', 'authenticated'] loop
    foreach v_column in array array['rejection_reason', 'rejected_at', 'source_department'] loop
      perform test_helpers.assert(
        not has_column_privilege(v_role, 'public.jobs', v_column, 'select'),
        format('%s cannot read %s', v_role, v_column)
      );
    end loop;
    perform test_helpers.assert(
      not has_function_privilege(v_role, 'public.admin_update_job(uuid, text, integer, text)', 'execute'),
      format('%s cannot run admin_update_job', v_role)
    );
  end loop;
  perform test_helpers.assert(
    (select count(*) from pg_proc where proname = 'admin_update_job' and pronamespace = 'public'::regnamespace) = 1,
    'admin_update_job has a single overload'
  );
end;
$$;

set role anon;
do $$
begin
  call test_helpers.expect_error('select rejection_reason from public.jobs', '42501');
end;
$$;
reset role;

rollback;

\echo 'rejection reason tests passed'
