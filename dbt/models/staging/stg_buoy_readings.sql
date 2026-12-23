-- One row per buoy per reading, in knots, feet and Fahrenheit.
-- The same reading can arrive in several daily files; keep the latest copy.
with latest as (
    select *
    from {{ source('raw', 'observations') }}
    qualify row_number() over (partition by station_id, observed_at_utc order by extracted_at_utc desc) = 1
),

converted as (
    select
        station_id,
        observed_at_utc,
        wind_dir_deg,
        wind_ms * 1.943844 as wind_kt,
        gust_ms * 1.943844 as gust_kt,
        wave_height_m * 3.28084 as seas_ft,
        wave_period_s as period_s,
        water_c * 9 / 5 + 32 as water_f
    from latest
)

select
    station_id,
    observed_at_utc,
    {{ to_pacific('observed_at_utc') }} as observed_at_local,
    wind_dir_deg,
    {{ plausible('wind_kt', 0, 120) }} as wind_kt,
    {{ plausible('gust_kt', 0, 150) }} as gust_kt,
    {{ plausible('seas_ft', 0, 60) }} as seas_ft,
    {{ plausible('period_s', 1, 30) }} as period_s,
    {{ plausible('water_f', 40, 90) }} as water_f
from converted
