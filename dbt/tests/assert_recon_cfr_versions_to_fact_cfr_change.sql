-- Reconciliation: no rows lost between layers. Fails if the two counts differ.
WITH a AS (SELECT COUNT(*) AS n FROM {{ ref('fact_cfr_change') }}),
     e AS (SELECT COUNT(*) AS n FROM {{ ref('cfr_versions') }})
SELECT a.n AS actual, e.n AS expected FROM a, e WHERE a.n <> e.n
