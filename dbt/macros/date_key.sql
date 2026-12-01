{#- Turns a date into a DIM_DATE key (YYYYMMDD), or -1 if missing or out of range.
    Replaces the GOLD.DATE_KEY() function from 05_gold_load.sql. -#}
{% macro date_key(d) -%}
IFF(({{ d }}) BETWEEN '1990-01-01'::DATE AND '2035-12-31'::DATE, TO_NUMBER(TO_CHAR(({{ d }}), 'YYYYMMDD')), -1)
{%- endmacro %}
