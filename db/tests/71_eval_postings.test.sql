-- Contract tests for the private eval text and its read-only role.
-- Runs in a single rolled-back transaction.
\set ON_ERROR_STOP on
\set QUIET on

begin;

create schema test_helpers;
grant usage on schema test_helpers to anon, authenticated, service_role, eval_reader;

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

grant execute on procedure test_helpers.expect_error(text, text) to anon, authenticated, service_role, eval_reader;
grant execute on function test_helpers.assert(boolean, text) to anon, authenticated, service_role, eval_reader;

set role service_role;
insert into public.eval_postings (id, title, body)
values ('greenhouse:orbit:1', 'Agent Engineer', E'Research\nInvented posting text.');
do $$
begin
  call test_helpers.expect_error(
    $f$insert into public.eval_postings (id, title, body) values ('no-provider', 'Agent Engineer', 'text')$f$, '23514');
end;
$$;
reset role;

-- eval_reader reads the text and cannot change it, whatever its session settings.
set role eval_reader;
do $$
begin
  perform test_helpers.assert(
    (select body from public.eval_postings where id = 'greenhouse:orbit:1') = E'Research\nInvented posting text.',
    'eval_reader reads the eval text'
  );
  call test_helpers.expect_error(
    $f$insert into public.eval_postings (id, title, body) values ('greenhouse:orbit:2', 'x', 'y')$f$, '42501');
  call test_helpers.expect_error($f$update public.eval_postings set title = 'x'$f$, '42501');
  call test_helpers.expect_error('delete from public.eval_postings', '42501');
  call test_helpers.expect_error('truncate public.eval_postings', '42501');
  call test_helpers.expect_error('create table public.eval_scratch (id integer)', '42501');
  call test_helpers.expect_error('select id from public.jobs', '42501');
end;
$$;
reset role;

-- Nothing else in the public schema is reachable, now or after later migrations.
do $$
declare
  v_reachable text;
begin
  select string_agg(c.relname, ', ') into v_reachable
    from pg_class c
   where c.relnamespace = 'public'::regnamespace
     and c.relkind in ('r', 'p', 'v', 'm', 'f')
     and c.relname <> 'eval_postings'
     and (has_table_privilege('eval_reader', c.oid, 'select, insert, update, delete, truncate, references, trigger')
          or has_any_column_privilege('eval_reader', c.oid, 'select, insert, update, references'));
  perform test_helpers.assert(v_reachable is null, format('eval_reader reaches other tables: %s', v_reachable));

  select string_agg(p.oid::regprocedure::text, ', ') into v_reachable
    from pg_proc p
   where p.pronamespace = 'public'::regnamespace
     and has_function_privilege('eval_reader', p.oid, 'execute');
  perform test_helpers.assert(v_reachable is null, format('eval_reader can run functions: %s', v_reachable));

  perform test_helpers.assert(
    (select not rolsuper and not rolcreaterole and not rolcreatedb and not rolbypassrls and not rolcanlogin
       from pg_roles where rolname = 'eval_reader'),
    'eval_reader is unprivileged and the migration gives it no login'
  );
  perform test_helpers.assert(
    not exists (
      select 1 from pg_auth_members m join pg_roles r on r.oid = m.member where r.rolname = 'eval_reader'
    ),
    'eval_reader is a member of no other role'
  );
  perform test_helpers.assert(
    (select setconfig @> array['default_transaction_read_only=on', 'statement_timeout=30s']
       from pg_db_role_setting s join pg_roles r on r.oid = s.setrole
      where r.rolname = 'eval_reader' and s.setdatabase = 0),
    'eval_reader is read-only by default and has a statement timeout'
  );
  perform test_helpers.assert(
    (select relrowsecurity from pg_class where oid = 'public.eval_postings'::regclass),
    'RLS enabled on eval_postings'
  );
end;
$$;

set role anon;
do $$
begin
  call test_helpers.expect_error('select * from public.eval_postings', '42501');
end;
$$;
reset role;

set role authenticated;
do $$
begin
  call test_helpers.expect_error('select * from public.eval_postings', '42501');
end;
$$;
reset role;

rollback;

\echo 'eval postings tests passed'
