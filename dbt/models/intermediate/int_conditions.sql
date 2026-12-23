-- Everything the score and the safety call need, one row per run, island and date.
with r as (
    select
        run_date, island_id,
        {% for m in ['swell', 'wind', 'water'] -%}
        max(value) filter (metric = '{{ m }}') as {{ m }}_value,
        max(extra) filter (metric = '{{ m }}') as {{ m }}_extra,
        max(dir_deg) filter (metric = '{{ m }}') as {{ m }}_dir_deg,
        max(station_id) filter (metric = '{{ m }}') as {{ m }}_station_id,
        max(station_name) filter (metric = '{{ m }}') as {{ m }}_station_name,
        max(station_rank) filter (metric = '{{ m }}') as {{ m }}_station_rank,
        max(distance_nm) filter (metric = '{{ m }}') as {{ m }}_distance_nm,
        max(observed_at_utc) filter (metric = '{{ m }}') as {{ m }}_observed_at_utc,
        max(age_hours) filter (metric = '{{ m }}') as {{ m }}_age_hours,
        coalesce(bool_or(is_fresh) filter (metric = '{{ m }}'), false) as {{ m }}_is_fresh{% if not loop.last %},{% endif %}
        {% endfor %}
    from {{ ref('int_latest_readings') }}
    group by run_date, island_id
),

alerts_feed as (
    select run_date, bool_or(status = 'ok') as alerts_ok
    from {{ ref('stg_feed_runs') }} where feed = 'alerts'
    group by run_date
)

select
    d.run_date, d.as_of_utc, d.island_id, d.target_date, d.lead_days,
    d.sunrise_utc, d.sunset_utc, d.moon_phase, d.moon_lit_pct, d.moon_days_from_peak,

    f.forecast_source, f.wind_kt as forecast_wind_kt, f.gust_kt as forecast_gust_kt,
    f.seas_ft as forecast_seas_ft, f.period_s as forecast_period_s, f.coverage as forecast_coverage,
    f.issued_at_utc as forecast_issued_at_utc, f.age_hours as forecast_age_hours, f.zone_words, f.zone_headline,

    r.swell_value as buoy_seas_ft, r.swell_extra as buoy_period_s, r.swell_station_id, r.swell_station_name,
    r.swell_station_rank, r.swell_distance_nm, r.swell_observed_at_utc, r.swell_age_hours,
    coalesce(r.swell_is_fresh, false) as swell_is_fresh,
    r.wind_value as buoy_wind_kt, r.wind_extra as buoy_gust_kt, r.wind_dir_deg as buoy_wind_dir_deg,
    r.wind_station_id, r.wind_station_name, r.wind_distance_nm, r.wind_observed_at_utc, r.wind_age_hours,
    coalesce(r.wind_is_fresh, false) as wind_is_fresh,
    r.water_value as buoy_water_f, r.water_station_id, r.water_station_name, r.water_distance_nm,
    r.water_observed_at_utc, r.water_age_hours, coalesce(r.water_is_fresh, false) as water_is_fresh,

    t.swing_ft as tide_swing_ft, t.swing_direction, t.swing_from_utc, t.swing_to_utc,
    t.station_id as tide_station_id, t.station_name as tide_station_name, t.distance_nm as tide_distance_nm,

    coalesce(a.events, []) as alert_events,
    coalesce(af.alerts_ok, false) as alerts_ok,

    -- What the score uses. Wind is always the forecast. Today's seas come from the
    -- buoy when it is reporting; other days, and gaps, use the forecast.
    f.wind_kt as score_wind_kt,
    case when d.lead_days = 0 and coalesce(r.swell_is_fresh, false) then 'buoy'
         when f.seas_ft is not null then 'forecast' end as swell_source,
    case swell_source when 'buoy' then r.swell_value when 'forecast' then f.seas_ft end as score_seas_ft,
    case swell_source when 'buoy' then r.swell_extra when 'forecast' then f.period_s end as score_period_s,
    case when r.water_is_fresh then r.water_value end as score_water_f
from {{ ref('int_island_dates') }} as d
left join r using (run_date, island_id)
left join {{ ref('int_forecast_days') }} as f using (run_date, island_id, target_date)
left join {{ ref('int_tide_days') }} as t using (run_date, island_id, target_date)
left join {{ ref('int_alert_days') }} as a using (run_date, island_id, target_date)
left join alerts_feed as af on af.run_date = d.run_date
