-- Reconciliation: no rows lost between layers. Fails if the two counts differ.
WITH a AS (SELECT COUNT(DISTINCT payload:document_number::STRING) AS n FROM {{ source('bronze', 'RAW_FEDERAL_REGISTER') }}),
     e AS (SELECT COUNT(*) AS n FROM {{ ref('rules') }})
SELECT a.n AS actual, e.n AS expected FROM a, e WHERE a.n <> e.n
