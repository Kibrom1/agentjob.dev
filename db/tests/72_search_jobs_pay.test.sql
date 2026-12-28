\set ON_ERROR_STOP on

-- search_jobs(p_has_salary, p_sort): 20261228000000_search_jobs_pay.sql.
begin;

create schema test_helpers;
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

do $$
declare
  v_desc text := repeat('A description long enough for the constraint. ', 5);
  v_titles text[];
begin
  insert into public.jobs (status, source, title, company, location, workplace_type, category_slug,
                           description, apply_url, salary_min, salary_max, salary_currency, published_at, expires_at)
  select 'active', 'admin', t.title, 'PayCo', 'Remote', 'remote', 'agent-platform', v_desc, 'https://x.test',
         t.low, t.high, t.currency, now() - t.age, now() + interval '29 days'
    from (values
      ('Unlisted pay role',  null::int, null::int, 'USD', interval '1 hour'),
      ('Lower dollar role',  100000,    150000,    'USD', interval '2 hours'),
      ('Higher dollar role', 200000,    300000,    'USD', interval '3 hours'),
      ('Pound role',         400000,    500000,    'GBP', interval '4 hours'),
      ('Floor only role',    250000,    null,      'USD', interval '5 hours')
    ) as t(title, low, high, currency, age);

  select array_agg(title) into v_titles from public.search_jobs(p_query => 'PayCo');
  perform test_helpers.assert(cardinality(v_titles) = 5, 'defaults return every role');

  select array_agg(title) into v_titles from public.search_jobs(p_query => 'PayCo', p_has_salary => true);
  perform test_helpers.assert(cardinality(v_titles) = 4 and not 'Unlisted pay role' = any (v_titles), 'pay filter');

  select array_agg(title) into v_titles from public.search_jobs(p_query => 'PayCo', p_sort => 'salary');
  perform test_helpers.assert(
    v_titles = array['Higher dollar role', 'Floor only role', 'Lower dollar role', 'Pound role', 'Unlisted pay role'],
    'pay sort: dollars by top of range, then other currencies, then unlisted');

  perform test_helpers.assert(
    (select total_count from public.search_jobs(p_query => 'PayCo', p_has_salary => true, p_limit => 1)) = 4,
    'the count covers every page');
end;
$$;

rollback;

\echo 'search pay tests passed'
