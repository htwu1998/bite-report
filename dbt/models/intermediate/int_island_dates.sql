-- The frame everything hangs on: each run, each island, today and the seven days after it,
-- with the fishing day for each date. Today's fishing day starts at the run if that is later.
with days as (
    select
        r.run_date,
        r.as_of_utc,
        i.island_id,
        i.zone_id,
        a.local_date as target_date,
        date_diff('day', r.run_date, a.local_date) as lead_days,
        a.sunrise_utc,
        a.sunset_utc,
        a.moon_phase,
        a.moon_lit_pct,
        a.moon_days_from_peak,
        a.sunrise_utc - interval '{{ (var("scoring")["hours_before_sunrise"] * 60) | int }} minutes' as day_start_utc
    from {{ ref('stg_runs') }} as r
    cross join {{ ref('islands') }} as i
    inner join {{ ref('stg_astro') }} as a
        on a.run_date = r.run_date and a.island_id = i.island_id
)

select
    *,
    case
        when lead_days = 0 then least(greatest(day_start_utc, as_of_utc), sunset_utc - interval '1 hour')
        else day_start_utc
    end as window_start_utc,
    sunset_utc as window_end_utc
from days
