-- How the outlook held up: each past forecast score next to the score that day actually got.
select
    o.target_date,
    o.island_id,
    o.lead_days,
    o.report_date as forecast_on,
    o.score as outlook_score,
    d.score as day_score,
    o.score - d.score as miss,
    o.safety as outlook_safety,
    d.safety as day_safety
from {{ ref('fct_island_outlook') }} as o
inner join {{ ref('fct_island_day') }} as d
    on d.island_id = o.island_id and d.report_date = o.target_date
where o.score is not null and d.score is not null
