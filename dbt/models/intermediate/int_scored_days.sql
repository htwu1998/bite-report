-- Score and safety for today and each day ahead. The two never touch: a day can
-- score 90 and still say stay in. Limits are checked on whole numbers, the same
-- ones the page shows, so "8 ft" never appears without its flag.
{% set s = var('scoring')['safety'] %}
{% set scoring = var('scoring') %}
with score as (
    select
        run_date, island_id, target_date,
        -- A part with no reading is left out and the rest are scaled up to 100.
        -- With no wind or no wave height there is no score at all.
        case when count(*) filter (part in ('wind', 'swell_height') and points is not null) = 2
            then round(sum(points * weight) / sum(weight) filter (points is not null))::integer
        end as score,
        coalesce(sum(weight) filter (points is not null), 0) as weight_counted,
        list(part order by part_order) filter (points is null) as parts_missing
    from {{ ref('int_score_parts') }}
    group by run_date, island_id, target_date
),

worst as (
    select
        c.*,
        lead_days = 0 and wind_is_fresh as use_buoy_wind,
        lead_days = 0 and swell_is_fresh as use_buoy_seas,
        greatest(forecast_wind_kt, case when use_buoy_wind then buoy_wind_kt end) as worst_wind_kt,
        greatest(forecast_gust_kt, case when use_buoy_wind then buoy_gust_kt end) as worst_gust_kt,
        greatest(forecast_seas_ft, case when use_buoy_seas then buoy_seas_ft end) as worst_seas_ft
    from {{ ref('int_conditions') }} as c
),

flags as (
    select
        *,
        list_filter(
            list_concat(
                alert_events,
                [
                    case when round(worst_wind_kt) >= {{ s['wind_kt'] }} then 'wind to ' || round(worst_wind_kt)::integer || ' kt' end,
                    case when round(worst_gust_kt) >= {{ s['gust_kt'] }} then 'gusts to ' || round(worst_gust_kt)::integer || ' kt' end,
                    case when round(worst_seas_ft) >= {{ s['seas_ft'] }} then 'seas to ' || round(worst_seas_ft)::integer || ' ft' end,
                    case
                        when forecast_seas_ft >= {{ s['steep_seas_ft'] }} and forecast_period_s <= {{ s['steep_period_s'] }}
                            then 'steep ' || round(forecast_seas_ft)::integer || ' ft seas ' || round(forecast_period_s)::integer || ' seconds apart'
                        when use_buoy_seas and buoy_seas_ft >= {{ s['steep_seas_ft'] }} and buoy_period_s <= {{ s['steep_period_s'] }}
                            then 'steep ' || round(buoy_seas_ft)::integer || ' ft seas ' || round(buoy_period_s)::integer || ' seconds apart'
                    end,
                    case when lead_days = 0 and not alerts_ok and zone_headline is not null then zone_headline end
                ]
            ),
            lambda x: x is not null
        ) as stay_in_reasons,
        list_filter(
            [
                case when forecast_wind_kt is null or forecast_seas_ft is null then 'no forecast' end,
                case when forecast_source = 'grid' and forecast_gust_kt is null then 'no gust forecast' end,
                case when lead_days = 0 and not alerts_ok then 'advisories did not load' end
            ],
            lambda x: x is not null
        ) as unknown_reasons
    from worst
)

select
    f.*,
    sc.score,
    sc.weight_counted,
    coalesce(sc.parts_missing, []) as parts_missing,
    case
        {% for b in scoring['bands'] -%}
        when sc.score >= {{ b['min'] }} then '{{ b["label"] }}'
        {% endfor %}
    end as band,
    -- Missing safety data is never the same as an all clear.
    case
        when len(f.stay_in_reasons) > 0 then 'stay_in'
        when len(f.unknown_reasons) > 0 then 'unknown'
        else 'no_flags'
    end as safety,
    coalesce(sc.score >= {{ scoring['good_score'] }}, false) and safety = 'no_flags' as is_good_day
from flags as f
left join score as sc using (run_date, island_id, target_date)
