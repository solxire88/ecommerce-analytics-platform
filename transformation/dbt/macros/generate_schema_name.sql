{# Use the schema from dbt_project.yml as is. dbt would otherwise prefix it with the profile dataset. #}
{% macro generate_schema_name(custom_schema_name, node) %}
    {{ (custom_schema_name or target.schema) | trim }}
{% endmacro %}
