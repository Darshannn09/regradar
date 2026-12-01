WITH s AS (
  SELECT
    payload:station_id::STRING                         AS station_id,
    payload:name::STRING                               AS station_name,
    payload:municipality::STRING                       AS municipality,
    payload:lat::DOUBLE                                AS lat,
    payload:lon::DOUBLE                                AS lon,
    payload:lines                                      AS lines,
    ARRAY_SIZE(payload:lines)                          AS line_count
  FROM {{ source('bronze', 'RAW_MBTA_STATIONS') }}
)
SELECT s.*, n.neighborhood_name
FROM s
LEFT JOIN {{ ref('neighborhoods') }} n ON ST_CONTAINS(n.geog, ST_MAKEPOINT(s.lon, s.lat))
QUALIFY ROW_NUMBER() OVER (PARTITION BY s.station_id ORDER BY n.neighborhood_name) = 1
