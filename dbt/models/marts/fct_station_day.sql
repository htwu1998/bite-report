-- Daily buoy history, for the recent-history charts.
select
    station_id,
    observed_at_local::date as local_date,
    max(seas_ft) as seas_max_ft,
    avg(water_f) as water_avg_f,
    max(wind_kt) as wind_max_kt,
    count(*) as reading_count
from {{ ref('stg_buoy_readings') }}
group by all
