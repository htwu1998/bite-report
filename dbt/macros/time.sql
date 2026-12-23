{# Timestamps are stored as plain UTC. This turns one into Pacific clock time. #}
{% macro to_pacific(ts) -%}
    (({{ ts }}) at time zone 'UTC') at time zone 'America/Los_Angeles'
{%- endmacro %}

{% macro to_utc(local_ts) -%}
    (({{ local_ts }}) at time zone 'America/Los_Angeles') at time zone 'UTC'
{%- endmacro %}

{# Hours that two time spans share, never below zero. #}
{% macro overlap_hours(from_a, to_a, from_b, to_b) -%}
    greatest(0, date_diff('second', greatest({{ from_a }}, {{ from_b }}), least({{ to_a }}, {{ to_b }})) / 3600.0)
{%- endmacro %}

{# A value, or null when it is outside what the instrument could really see. #}
{% macro plausible(value, low, high) -%}
    case when {{ value }} between {{ low }} and {{ high }} then {{ value }} end
{%- endmacro %}
