-- Primary neighborhood = the neighborhood where most of that ZIP's food establishments sit
WITH z AS (
  SELECT zip_code FROM {{ ref('business_counts') }} WHERE zip_code IS NOT NULL
  UNION
  SELECT zip_code FROM {{ ref('food_establishments') }} WHERE zip_code IS NOT NULL
),
hood AS (SELECT zip_code, MODE(neighborhood_name) AS primary_neighborhood
         FROM {{ ref('food_establishments') }} GROUP BY zip_code),
city AS (SELECT LPAD(NULLIF(SPLIT_PART(payload:zip::STRING, '.', 1), ''), 5, '0') AS zip_code,
                MODE(payload:city::STRING) AS city
         FROM {{ source('bronze', 'RAW_BOSTON_FOOD_LICENSES') }} GROUP BY 1)
SELECT -1 AS zip_key, '00000' AS zip_code, NULL AS city, NULL AS primary_neighborhood_name
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY z.zip_code), z.zip_code, LEFT(city.city, 50), LEFT(hood.primary_neighborhood, 100)
FROM z
LEFT JOIN hood ON hood.zip_code = z.zip_code
LEFT JOIN city ON city.zip_code = z.zip_code
