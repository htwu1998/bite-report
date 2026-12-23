select
    run_date, island_id, local_date, sunrise_utc, sunset_utc,
    moon_phase, moon_lit_pct, moon_days_from_peak
from {{ source('raw', 'astro') }}
