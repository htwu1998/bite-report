{# For the latest run: rows whose newest reading is older than it should be. #}
{% test fresh_at_last_run(model, column_name, group_by, max_hours) %}
with latest as (select max(as_of_utc) as as_of_utc from {{ ref('stg_runs') }})
select {{ group_by }}, max({{ column_name }}) as newest, any_value(as_of_utc) as as_of_utc
from {{ model }} cross join latest
where {{ column_name }} <= as_of_utc
group by {{ group_by }}
having date_diff('minute', max({{ column_name }}), any_value(as_of_utc)) > {{ max_hours }} * 60
{% endtest %}
