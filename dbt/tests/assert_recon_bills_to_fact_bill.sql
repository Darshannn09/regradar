-- Reconciliation: no rows lost between layers. Fails if the two counts differ.
WITH a AS (SELECT COUNT(*) AS n FROM {{ ref('fact_bill') }}),
     e AS (SELECT (SELECT COUNT(*) FROM {{ ref('bills') }}) + (SELECT COUNT(*) FROM {{ ref('ma_bills') }}) AS n)
SELECT a.n AS actual, e.n AS expected FROM a, e WHERE a.n <> e.n
