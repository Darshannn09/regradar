-- Reconciliation: no rows lost between layers. Fails if the two counts differ.
WITH a AS (SELECT COUNT(*) AS n FROM {{ ref('fact_rule') }}),
     e AS (SELECT (SELECT COUNT(*) FROM {{ ref('rules') }}) + (SELECT COUNT(*) FROM {{ ref('ma_regulations') }}) AS n)
SELECT a.n AS actual, e.n AS expected FROM a, e WHERE a.n <> e.n
