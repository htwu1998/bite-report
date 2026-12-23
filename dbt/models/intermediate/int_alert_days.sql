-- Marine advisories that touch each fishing day: alerts active now, plus the
-- advisories already drawn on the forecast grid for the days ahead.
{% set ignore = var('scoring')['safety']['ignore_alerts'] %}
with active as (
    select d.run_date, d.island_id, d.target_date, a.event
    from {{ ref('int_island_dates') }} as d
    inner join {{ ref('stg_alerts') }} as a
        on a.run_date = d.run_date and a.zone_id = d.zone_id
        and coalesce(a.starts_at_utc, d.as_of_utc) < d.window_end_utc
        and coalesce(a.ends_at_utc, d.as_of_utc + interval '24 hours') > d.window_start_utc
),

on_grid as (
    select d.run_date, d.island_id, d.target_date, coalesce(n.event, 'Marine hazard ' || g.label) as event
    from {{ ref('int_island_dates') }} as d
    inner join {{ ref('stg_forecast_grid') }} as g
        on g.run_date = d.run_date and g.island_id = d.island_id and g.metric = 'hazard'
        and g.valid_from_utc < d.window_end_utc and g.valid_to_utc > d.window_start_utc
    left join {{ ref('hazard_names') }} as n on n.code = g.label
)

select run_date, island_id, target_date, list(distinct event order by event) as events
from (select * from active union all select * from on_grid)
where event not in ({% for e in ignore %}'{{ e }}'{% if not loop.last %}, {% endif %}{% endfor %})
group by all
