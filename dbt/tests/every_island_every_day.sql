-- Every run has a row for all nine islands.
select r.run_date, count(d.island_id) as islands
from {{ ref('stg_runs') }} as r
left join {{ ref('fct_island_day') }} as d on d.report_date = r.run_date
group by r.run_date
having count(d.island_id) <> (select count(*) from {{ ref('islands') }})
