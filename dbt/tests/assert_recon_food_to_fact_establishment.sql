-- Reconciliation: no rows lost between layers. Fails if the two counts differ.
WITH a AS (SELECT COUNT(*) AS n FROM {{ ref('fact_establishment') }}),
     e AS (SELECT COUNT(*) AS n FROM {{ ref('food_establishments') }})
SELECT a.n AS actual, e.n AS expected FROM a, e WHERE a.n <> e.n
