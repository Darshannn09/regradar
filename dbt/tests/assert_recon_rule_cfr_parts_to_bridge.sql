-- Reconciliation: no rows lost between layers. Fails if the two counts differ.
WITH a AS (SELECT COUNT(*) AS n FROM {{ ref('bridge_rule_cfr_part') }}),
     e AS (SELECT COUNT(*) AS n FROM {{ ref('rule_cfr_parts') }})
SELECT a.n AS actual, e.n AS expected FROM a, e WHERE a.n <> e.n
