WITH t AS (
  SELECT
    payload:geoid::STRING                              AS geoid,
    payload:NAME::STRING                               AS tract_name,
    TRY_TO_NUMBER(payload:population::STRING)          AS population,
    TRY_TO_NUMBER(payload:age_18_34::STRING)           AS age_18_34,
    TRY_TO_NUMBER(payload:median_income::STRING)       AS median_income,
    TRY_TO_DOUBLE(payload:median_age::STRING)          AS median_age,
    TRY_TO_DOUBLE(payload:lat::STRING)                 AS lat,
    TRY_TO_DOUBLE(payload:lon::STRING)                 AS lon
  FROM {{ source('bronze', 'RAW_CENSUS_ACS') }}
)
SELECT t.*, n.neighborhood_name
FROM t
LEFT JOIN {{ ref('neighborhoods') }} n ON ST_CONTAINS(n.geog, ST_MAKEPOINT(t.lon, t.lat))
QUALIFY ROW_NUMBER() OVER (PARTITION BY t.geoid ORDER BY n.neighborhood_name) = 1
