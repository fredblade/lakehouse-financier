{# Use the configured schema name as-is (core, analytics) instead of prefixing the target schema. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
  {{ (custom_schema_name or target.schema) | trim }}
{%- endmacro %}
