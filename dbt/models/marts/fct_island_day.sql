-- The final table: one row per island per day.
select
    run_date as report_date,
    s.island_id,
    i.name as island_name,
    s.* exclude (run_date, island_id, target_date, lead_days, use_buoy_wind, use_buoy_seas, zone_words)
from {{ ref('int_scored_days') }} as s
inner join {{ ref('islands') }} as i using (island_id)
where lead_days = 0
