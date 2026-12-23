-- Every part of every score, so the page can show the working.
select
    run_date as report_date,
    island_id,
    target_date,
    lead_days,
    part,
    part_order,
    weight,
    reading,
    points,
    points * weight / 100 as score_points
from {{ ref('int_score_parts') }}
