{# SQL that differs between BigQuery (cloud) and DuckDB (local) #}

{% macro nanos_to_timestamp(column) %}
    {{ return(adapter.dispatch('nanos_to_timestamp')(column)) }}
{% endmacro %}

{% macro bigquery__nanos_to_timestamp(column) %}timestamp_micros(cast({{ column }} / 1000 as int64)){% endmacro %}

{% macro duckdb__nanos_to_timestamp(column) %}make_timestamp(cast({{ column }} // 1000 as bigint)){% endmacro %}


{% macro month_start(column) %}
    {{ return(adapter.dispatch('month_start')(column)) }}
{% endmacro %}

{% macro bigquery__month_start(column) %}date_trunc({{ column }}, month){% endmacro %}

{% macro duckdb__month_start(column) %}cast(date_trunc('month', {{ column }}) as date){% endmacro %}


{# One row per day, in a column called date_actual #}
{% macro date_spine_days(first_day, last_day) %}
    {{ return(adapter.dispatch('date_spine_days')(first_day, last_day)) }}
{% endmacro %}

{% macro bigquery__date_spine_days(first_day, last_day) %}
    select date_actual
    from unnest(generate_date_array('{{ first_day }}', '{{ last_day }}', interval 1 day)) as date_actual
{% endmacro %}

{% macro duckdb__date_spine_days(first_day, last_day) %}
    select cast(unnest(generate_series(date '{{ first_day }}', date '{{ last_day }}', interval 1 day)) as date) as date_actual
{% endmacro %}


{# 1 = Sunday ... 7 = Saturday #}
{% macro day_of_week(column) %}
    {{ return(adapter.dispatch('day_of_week')(column)) }}
{% endmacro %}

{% macro bigquery__day_of_week(column) %}extract(dayofweek from {{ column }}){% endmacro %}

{% macro duckdb__day_of_week(column) %}extract(dayofweek from {{ column }}) + 1{% endmacro %}


{% macro format_day(column, pattern) %}
    {{ return(adapter.dispatch('format_day')(column, pattern)) }}
{% endmacro %}

{% macro bigquery__format_day(column, pattern) %}format_date('{{ pattern }}', {{ column }}){% endmacro %}

{% macro duckdb__format_day(column, pattern) %}strftime({{ column }}, '{{ pattern }}'){% endmacro %}
