-- One row per run, island, date and part of the score.
with readings as (
    {% set columns = {
        'wind': 'score_wind_kt', 'swell_height': 'score_seas_ft', 'swell_period': 'score_period_s',
        'tide': 'tide_swing_ft', 'water': 'score_water_f', 'moon': 'moon_days_from_peak'
    } -%}
    {% for part, weight in var('scoring')['weights'].items() -%}
    select run_date, island_id, target_date, lead_days, '{{ part }}' as part, {{ loop.index }} as part_order,
        {{ weight }}::double as weight, {{ columns[part] }}::double as reading
    from {{ ref('int_conditions') }}
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
)

select
    r.*,
    case
        when c.x1 = 'infinity'::double or c.x0 = '-infinity'::double then c.y0
        else c.y0 + (c.y1 - c.y0) * (r.reading - c.x0) / (c.x1 - c.x0)
    end as points
from readings as r
left join {{ ref('int_score_curves') }} as c
    on c.part = r.part and r.reading >= c.x0 and r.reading < c.x1
