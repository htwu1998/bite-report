-- The parts shown on the page must add up to the score shown on the page.
select d.report_date, d.island_id, d.score, sum(p.points * p.weight) / sum(p.weight) as from_parts
from {{ ref('fct_island_day') }} as d
inner join {{ ref('fct_score_parts') }} as p
    on p.report_date = d.report_date and p.island_id = d.island_id and p.lead_days = 0 and p.points is not null
where d.score is not null
group by all
having abs(d.score - from_parts) > 0.51
