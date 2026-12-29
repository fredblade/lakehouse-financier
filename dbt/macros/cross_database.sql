{# Everything that differs between DuckDB (local) and Snowflake lives in this file. #}

{% macro date_spine_days(start_date, end_date) %}
  {{ return(adapter.dispatch('date_spine_days', 'nordet')(start_date, end_date)) }}
{% endmacro %}

{% macro duckdb__date_spine_days(start_date, end_date) %}
select cast(day_series.generate_series as date) as date_day
from generate_series(date '{{ start_date }}', date '{{ end_date }}', interval 1 day) as day_series
{% endmacro %}

{% macro snowflake__date_spine_days(start_date, end_date) %}
select dateadd(day, row_number() over (order by seq4()) - 1, to_date('{{ start_date }}')) as date_day
from table(generator(rowcount => 4000))
qualify date_day <= to_date('{{ end_date }}')
{% endmacro %}


{% macro iso_weekday(column) %}
  {{ return(adapter.dispatch('iso_weekday', 'nordet')(column)) }}
{% endmacro %}

{% macro duckdb__iso_weekday(column) %}isodow({{ column }}){% endmacro %}

{% macro snowflake__iso_weekday(column) %}dayofweekiso({{ column }}){% endmacro %}


{% macro month_of(column) %}cast(date_trunc('month', {{ column }}) as date){% endmacro %}

{% macro date_key(column) -%}
  extract(year from {{ column }}) * 10000 + extract(month from {{ column }}) * 100 + extract(day from {{ column }})
{%- endmacro %}
