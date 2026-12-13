{#- Default: the custom schema name as given (staging, marts). Drills set
    --vars '{schema_suffix: _raw_drill}' so a scratch build lands in
    staging_raw_drill, never in the shared staging schema. -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ (custom_schema_name ~ var('schema_suffix', ''))
       if custom_schema_name else target.schema }}
{%- endmacro %}
