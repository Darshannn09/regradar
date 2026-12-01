SELECT -1 AS neighborhood_key, 'Outside Boston / unknown' AS neighborhood_name, NULL AS city,
       NULL AS area_sq_miles, NULL AS centroid_lat, NULL AS centroid_lon
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY neighborhood_name), LEFT(neighborhood_name, 100), 'Boston',
       area_sq_miles, centroid_lat, centroid_lon
FROM {{ ref('neighborhoods') }}
