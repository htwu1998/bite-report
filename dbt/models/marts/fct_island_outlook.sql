-- The next seven days: one row per report day, island and day ahead.
select
    run_date as report_date,
    island_id,
    target_date,
    lead_days,
    score,
    band,
    safety,
    stay_in_reasons,
    unknown_reasons,
    is_good_day,
    -- Forecasts get rougher with distance, and a score missing a part is rougher still.
    case
        when score is null then null
        when lead_days <= 3 and len(parts_missing) = 0 and forecast_coverage >= 0.75 then 'firm'
        else 'rough'
    end as confidence,
    parts_missing,
    forecast_source,
    forecast_issued_at_utc,
    forecast_wind_kt as wind_kt,
    forecast_gust_kt as gust_kt,
    forecast_seas_ft as seas_ft,
    forecast_period_s as period_s,
    score_water_f as water_f,
    tide_swing_ft,
    moon_phase,
    moon_days_from_peak,
    sunrise_utc,
    sunset_utc
from {{ ref('int_scored_days') }}
where lead_days between 1 and 7
