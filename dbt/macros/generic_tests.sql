{#
    Small, hand-written generic tests instead of pulling in the dbt_utils
    package for a handful of one-line checks — fewer moving parts for a
    learning project (see docs/roadmap.md's scope-cutting principles).
    A generic test macro fails when its SELECT returns any rows.
#}

{% test non_negative(model, column_name) %}
SELECT *
FROM {{ model }}
WHERE {{ column_name }} < 0
{% endtest %}

{% test in_range(model, column_name, min_value, max_value) %}
SELECT *
FROM {{ model }}
WHERE {{ column_name }} IS NOT NULL
  AND ({{ column_name }} < {{ min_value }} OR {{ column_name }} > {{ max_value }})
{% endtest %}
