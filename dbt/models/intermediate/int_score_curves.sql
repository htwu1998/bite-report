-- The curves from config/scoring.yml as line segments, flat past both ends.
with points as (
    {% for part, curve in var('scoring')['curves'].items() -%}
    {% for x, y in curve -%}
    select '{{ part }}' as part, {{ x }}::double as x, {{ y }}::double as y
    {%- if not loop.last %} union all {% endif %}
    {% endfor -%}
    {%- if not loop.last %} union all {% endif %}
    {% endfor %}
),

segments as (
    select part, x as x0, y as y0,
        lead(x) over (partition by part order by x) as x1,
        lead(y) over (partition by part order by x) as y1
    from points
)

select part, x0, y0, coalesce(x1, 'infinity'::double) as x1, coalesce(y1, y0) as y1
from segments
union all
select part, '-infinity'::double, arg_min(y, x), min(x), arg_min(y, x)
from points
group by part
