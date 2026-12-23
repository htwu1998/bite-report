{% test in_range(model, column_name, low, high) %}
select * from {{ model }}
where {{ column_name }} is not null and {{ column_name }} not between {{ low }} and {{ high }}
{% endtest %}
