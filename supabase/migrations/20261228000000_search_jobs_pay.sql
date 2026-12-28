-- Adds an optional "pay listed" filter and pay sort to search_jobs().
--
-- Both parameters have defaults that keep the old behaviour, so this can be
-- applied before the web app that uses them is deployed. The reverse order
-- breaks the two new filters.
--
-- A new argument list is a new function: drop the old one so there is exactly
-- one search_jobs, then re-issue its grants.
drop function if exists public.search_jobs(text, text, public.workplace_type, text, integer, integer, timestamptz);

create function public.search_jobs(
  p_query            text default null,
  p_category         text default null,
  p_workplace        public.workplace_type default null,
  p_tag              text default null,
  p_limit            integer default 30,
  p_offset           integer default 0,
  p_published_after  timestamptz default null,
  p_has_salary       boolean default false,
  p_sort             text default null
)
returns table (
  id               uuid,
  slug             text,
  title            text,
  company          text,
  company_logo_url text,
  location         text,
  workplace_type   public.workplace_type,
  job_type         public.job_type,
  category_slug    text,
  tags             text[],
  salary_min       integer,
  salary_max       integer,
  salary_currency  char(3),
  is_featured      boolean,
  published_at     timestamptz,
  total_count      bigint
)
language plpgsql
stable
security invoker
set search_path = ''
as $$
declare
  v_query  tsquery;
  v_limit  integer := least(greatest(coalesce(p_limit, 30), 1), 100);
  v_offset integer := least(greatest(coalesce(p_offset, 0), 0), 10000);
begin
  if p_query is not null and btrim(p_query) <> '' then
    v_query := websearch_to_tsquery('english'::regconfig, left(btrim(p_query), 200));
    if pg_catalog.numnode(v_query) = 0 then
      v_query := null;
    end if;
  end if;

  return query
  select
    j.id,
    j.slug,
    j.title,
    j.company,
    j.company_logo_url,
    j.location,
    j.workplace_type,
    j.job_type,
    j.category_slug,
    j.tags,
    j.salary_min,
    j.salary_max,
    j.salary_currency,
    (j.is_featured and j.featured_until > now()) as is_featured,
    j.published_at,
    count(*) over () as total_count
  from public.jobs as j
  where j.status = 'active'
    and j.expires_at > now()
    and (v_query is null or j.search_vector @@ v_query)
    and (p_category is null or j.category_slug = p_category)
    and (p_workplace is null or j.workplace_type = p_workplace)
    and (p_tag is null or j.tags @> array[p_tag])
    and (p_published_after is null or j.published_at > p_published_after)
    and (not coalesce(p_has_salary, false) or coalesce(j.salary_max, j.salary_min) is not null)
  order by
    (j.is_featured and j.featured_until > now()) desc,
    -- Pay sort: amounts in different currencies cannot be compared, so US
    -- dollar ranges come first, then each other currency, then unlisted.
    case when p_sort = 'salary' then
      case
        when coalesce(j.salary_max, j.salary_min) is null then 2
        when j.salary_currency = 'USD' then 0
        else 1
      end
    end,
    case when p_sort = 'salary' then j.salary_currency end,
    case when p_sort = 'salary' then coalesce(j.salary_max, j.salary_min) end desc nulls last,
    case when p_sort = 'salary' or v_query is null then 0 else ts_rank_cd(j.search_vector, v_query) end desc,
    j.published_at desc,
    j.id
  limit v_limit
  offset v_offset;
end;
$$;

comment on function public.search_jobs(text, text, public.workplace_type, text, integer, integer, timestamptz, boolean, text) is
  'Public job search/feed RPC. p_published_after, p_has_salary and p_sort (''salary'') are optional and applied before the LIMIT.';

revoke execute on function public.search_jobs(text, text, public.workplace_type, text, integer, integer, timestamptz, boolean, text)
  from public;
grant execute on function public.search_jobs(text, text, public.workplace_type, text, integer, integer, timestamptz, boolean, text)
  to anon, authenticated, service_role;
