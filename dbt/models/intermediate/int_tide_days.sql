-- The biggest rise or fall that overlaps daylight, for each run, island and date.
with swings as (
    select
        station_id,
        tide_at_utc as from_utc,
        lead(tide_at_utc) over w as to_utc,
        abs(lead(height_ft) over w - height_ft) as swing_ft,
        case when lead(height_ft) over w > height_ft then 'rising' else 'falling' end as direction
    from {{ ref('stg_tides') }}
    window w as (partition by station_id order by tide_at_utc)
)

select
    d.run_date, d.island_id, d.target_date,
    any_value(s.station_id) as station_id,
    any_value(st.name) as station_name,
    any_value(i.distance_nm) as distance_nm,
    max(s.swing_ft) as swing_ft,
    arg_max(s.direction, s.swing_ft) as swing_direction,
    arg_max(s.from_utc, s.swing_ft) as swing_from_utc,
    arg_max(s.to_utc, s.swing_ft) as swing_to_utc
from {{ ref('int_island_dates') }} as d
inner join {{ ref('island_stations') }} as i on i.island_id = d.island_id and i.role = 'tide' and i.rank = 1
inner join {{ ref('stations') }} as st on st.station_id = i.station_id
inner join swings as s
    on s.station_id = i.station_id
    and s.from_utc < d.sunset_utc and s.to_utc > d.sunrise_utc
    -- a gap in the predictions would look like one huge swing
    and date_diff('hour', s.from_utc, s.to_utc) <= 14
group by d.run_date, d.island_id, d.target_date
