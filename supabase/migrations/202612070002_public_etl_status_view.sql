create or replace view public.etl_status_public
with (security_barrier = true)
as
select id, pipeline_name, status, started_at, finished_at
from public.etl_logs;

grant select on public.etl_status_public to anon, authenticated;
