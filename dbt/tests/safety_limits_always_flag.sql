-- Any day over a safety limit must say stay in, whatever its score.
{% set s = var('scoring')['safety'] %}
select run_date, island_id, target_date, safety, worst_wind_kt, worst_gust_kt, worst_seas_ft
from {{ ref('int_scored_days') }}
where safety <> 'stay_in'
    and (round(worst_wind_kt) >= {{ s['wind_kt'] }} or round(worst_gust_kt) >= {{ s['gust_kt'] }}
        or round(worst_seas_ft) >= {{ s['seas_ft'] }} or len(alert_events) > 0)
