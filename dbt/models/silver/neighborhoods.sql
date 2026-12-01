WITH g AS (
  SELECT
    COALESCE(payload:properties:name::STRING, payload:properties:Name::STRING,
             payload:properties:NAME::STRING, payload:properties:neighborhood::STRING,
             payload:properties:Neighborhood::STRING, payload:properties:blockgr2020_neighborhood::STRING)
                                                       AS neighborhood_name,
    TRY_TO_GEOGRAPHY(TO_JSON(payload:geometry), TRUE)  AS geog
  FROM {{ source('bronze', 'RAW_BOSTON_NEIGHBORHOODS') }}
)
SELECT neighborhood_name, geog,
       ROUND(ST_AREA(geog) / 2589988.11, 2)            AS area_sq_miles,
       ST_Y(ST_CENTROID(geog))                         AS centroid_lat,
       ST_X(ST_CENTROID(geog))                         AS centroid_lon
FROM g
