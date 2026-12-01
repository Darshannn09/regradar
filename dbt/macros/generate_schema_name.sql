{#- dev target  -> DBT_DARSHAN_SILVER / DBT_DARSHAN_GOLD (safe to experiment)
    prod target -> SILVER / GOLD (the real schemas the app reads) -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
  {%- if custom_schema_name is none -%}{{ target.schema }}
  {%- elif target.name == 'prod' -%}{{ custom_schema_name | trim | upper }}
  {%- else -%}{{ target.schema }}_{{ custom_schema_name | trim | upper }}
  {%- endif -%}
{%- endmacro %}
