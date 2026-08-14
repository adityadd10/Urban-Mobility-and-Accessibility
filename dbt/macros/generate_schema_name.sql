{#
    Standard dbt override: by default, a model's `+schema: ANALYTICS` config
    gets APPENDED to the target schema (e.g. STAGING_ANALYTICS), which isn't
    what we want — we already have real RAW/STAGING/ANALYTICS/MONITORING
    schemas in Snowflake (snowflake/02_schemas.sql) and want models to land
    in exactly the schema they declare, nothing concatenated.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
