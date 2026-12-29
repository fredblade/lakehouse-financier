{# Snowflake only: attach the masking policies created by snowflake/03_masking.sql. No-op elsewhere. #}
{% macro apply_masking_policies() %}
  {% if target.type == 'snowflake' %}
    {% for column, policy in [('email', 'mask_email'), ('first_name', 'mask_name'), ('last_name', 'mask_name')] %}
      {% do run_query(
        'alter table ' ~ this ~ ' modify column ' ~ column
        ~ ' set masking policy nordet.security.' ~ policy ~ ' force'
      ) %}
    {% endfor %}
  {% endif %}
{% endmacro %}
