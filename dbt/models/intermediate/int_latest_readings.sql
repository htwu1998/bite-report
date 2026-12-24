-- For each run and island: the latest good swell, wind and water reading.
-- A nearby station that is reporting beats a nearer one that isn't. When none
-- are fresh, keep the newest reading there is so the page can show it with its age.
{% set max_age = var('scoring')['max_age_hours'] %}
with readings as (
    select station_id, observed_at_utc, 'swell' as metric, seas_ft as value, period_s as extra, null::double as dir_deg
    from {{ ref('stg_buoy_readings') }} where seas_ft is not null
    union all
    select station_id, observed_at_utc, 'wind', wind_kt, gust_kt, wind_dir_deg
    from {{ ref('stg_buoy_readings') }} where wind_kt is not null
    union all
    select station_id, observed_at_utc, 'water', water_f, null, null
    from {{ ref('stg_buoy_readings') }} where water_f is not null
),

latest_by_station as (
    select r.run_date, r.as_of_utc, o.*
    from {{ ref('stg_runs') }} as r
    inner join readings as o
        on o.observed_at_utc <= r.as_of_utc
        and o.observed_at_utc > r.as_of_utc - interval '30 days'
    qualify row_number() over (
        partition by r.run_date, o.station_id, o.metric order by o.observed_at_utc desc
    ) = 1
),

-- Buoys sometimes send a wave height with no period. Use that buoy's last good
-- period from inside the same time limit.
latest_period as (
    select r.run_date, o.station_id, arg_max(o.period_s, o.observed_at_utc) as period_s
    from {{ ref('stg_runs') }} as r
    inner join {{ ref('stg_buoy_readings') }} as o
        on o.observed_at_utc <= r.as_of_utc
        and o.observed_at_utc >= r.as_of_utc - interval '{{ max_age["swell"] }} hours'
    where o.period_s is not null
    group by r.run_date, o.station_id
),

for_islands as (
    select
        l.run_date, s.island_id, l.metric, l.station_id, st.name as station_name,
        s.rank as station_rank, s.distance_nm, l.observed_at_utc, l.value,
        case when l.metric = 'swell' then coalesce(l.extra, p.period_s) else l.extra end as extra,
        l.dir_deg,
        date_diff('minute', l.observed_at_utc, l.as_of_utc) / 60.0 as age_hours,
        date_diff('minute', l.observed_at_utc, l.as_of_utc) / 60.0 <= case l.metric
            when 'swell' then {{ max_age['swell'] }}
            when 'wind' then {{ max_age['wind'] }}
            else {{ max_age['water'] }}
        end as is_fresh
    from latest_by_station as l
    inner join {{ ref('island_stations') }} as s
        on s.station_id = l.station_id
        -- the swell buoys are also the water temperature buoys
        and s.role = case l.metric when 'water' then 'swell' else l.metric end
    inner join {{ ref('stations') }} as st on st.station_id = l.station_id
    left join latest_period as p on p.run_date = l.run_date and p.station_id = l.station_id
)

select *
from for_islands
qualify row_number() over (
    partition by run_date, island_id, metric
    order by is_fresh desc, case when is_fresh then station_rank end, observed_at_utc desc
) = 1
