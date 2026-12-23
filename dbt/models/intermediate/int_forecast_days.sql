-- One forecast per run, island and date. The gridded forecast comes first; the
-- written zone forecast fills in where the grid is missing. If today's download
-- failed, yesterday's forecast is used and its age is carried along.
{% set s = var('scoring') %}
with grid_pick as (
    select r.run_date, r.as_of_utc, g.island_id, max(g.run_date) as source_run_date
    from {{ ref('stg_runs') }} as r
    inner join {{ ref('stg_forecast_grid') }} as g
        on g.run_date between r.run_date - 1 and r.run_date
        and g.issued_at_utc > r.as_of_utc - interval '{{ s["max_age_hours"]["forecast"] }} hours'
    where g.metric <> 'hazard'
    group by all
),

grid_overlap as (
    select
        d.run_date, d.island_id, d.target_date, g.metric, g.value, g.issued_at_utc,
        {{ overlap_hours('g.valid_from_utc', 'g.valid_to_utc', 'd.window_start_utc', 'd.window_end_utc') }} as hours,
        date_diff('second', d.window_start_utc, d.window_end_utc) / 3600.0 as window_hours
    from {{ ref('int_island_dates') }} as d
    inner join grid_pick as p on p.run_date = d.run_date and p.island_id = d.island_id
    inner join {{ ref('stg_forecast_grid') }} as g
        on g.run_date = p.source_run_date and g.island_id = d.island_id
        and g.metric <> 'hazard'
        and g.valid_from_utc < d.window_end_utc and g.valid_to_utc > d.window_start_utc
),

grid_metric as (
    select
        run_date, island_id, target_date, metric,
        max(issued_at_utc) as issued_at_utc,
        max(value) as top_value,
        sum(value * hours) / nullif(sum(hours), 0) as mean_value,
        sum(hours) / any_value(window_hours) as coverage
    from grid_overlap
    where hours > 0
    group by all
    having sum(hours) / any_value(window_hours) >= {{ s['min_forecast_coverage'] }}
),

grid_day as (
    select
        run_date, island_id, target_date,
        max(issued_at_utc) as issued_at_utc,
        max(top_value) filter (metric = 'wind_kt') as wind_kt,
        max(top_value) filter (metric = 'gust_kt') as gust_kt,
        max(top_value) filter (metric = 'seas_ft') as seas_ft,
        max(mean_value) filter (metric = 'period_s') as period_s,
        min(coverage) filter (metric in ('wind_kt', 'seas_ft')) as coverage
    from grid_metric
    group by all
),

zone_pick as (
    select r.run_date, z.zone_id, max(z.run_date) as source_run_date
    from {{ ref('stg_runs') }} as r
    inner join {{ ref('stg_forecast_zone') }} as z
        on z.run_date between r.run_date - 1 and r.run_date
        and z.issued_at_utc > r.as_of_utc - interval '{{ s["max_age_hours"]["forecast"] }} hours'
    group by all
),

zone_day as (
    select
        p.run_date, z.zone_id, z.target_date,
        max(z.issued_at_utc) as issued_at_utc,
        max(z.wind_kt) as wind_kt, max(z.gust_kt) as gust_kt,
        max(z.seas_ft) as seas_ft, max(z.period_s) as period_s,
        string_agg(z.words, ' ' order by z.period_seq) as words
    from zone_pick as p
    inner join {{ ref('stg_forecast_zone') }} as z
        on z.run_date = p.source_run_date and z.zone_id = p.zone_id
    where z.is_daytime
    group by all
),

zone_headline as (
    select p.run_date, z.zone_id, any_value(z.headline) as headline
    from zone_pick as p
    inner join {{ ref('stg_forecast_zone') }} as z
        on z.run_date = p.source_run_date and z.zone_id = p.zone_id
    group by all
)

select
    d.run_date, d.island_id, d.target_date, d.lead_days,
    case
        when g.wind_kt is not null and g.seas_ft is not null then 'grid'
        when z.wind_kt is not null and z.seas_ft is not null then 'zone'
    end as forecast_source,
    case forecast_source when 'grid' then g.wind_kt when 'zone' then z.wind_kt end as wind_kt,
    case forecast_source when 'grid' then g.gust_kt when 'zone' then z.gust_kt end as gust_kt,
    case forecast_source when 'grid' then g.seas_ft when 'zone' then z.seas_ft end as seas_ft,
    case forecast_source when 'grid' then g.period_s when 'zone' then z.period_s end as period_s,
    case forecast_source when 'grid' then g.coverage when 'zone' then 1 end as coverage,
    case forecast_source when 'grid' then g.issued_at_utc when 'zone' then z.issued_at_utc end as issued_at_utc,
    date_diff('minute', case forecast_source when 'grid' then g.issued_at_utc when 'zone' then z.issued_at_utc end, d.as_of_utc) / 60.0 as age_hours,
    z.words as zone_words,
    h.headline as zone_headline
from {{ ref('int_island_dates') }} as d
left join grid_day as g using (run_date, island_id, target_date)
left join zone_day as z on z.run_date = d.run_date and z.zone_id = d.zone_id and z.target_date = d.target_date
left join zone_headline as h on h.run_date = d.run_date and h.zone_id = d.zone_id
