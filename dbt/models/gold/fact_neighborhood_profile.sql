-- Periodic snapshot: one row per neighborhood for today's snapshot
WITH res AS (SELECT neighborhood_name, SUM(population) AS residents, SUM(age_18_34) AS age_18_34,
                    MEDIAN(median_income) AS median_income
             FROM {{ ref('census_tracts') }} GROUP BY 1),
     col AS (SELECT neighborhood_name, COUNT(*) AS colleges, SUM(total_students) AS students
             FROM {{ ref('colleges') }} GROUP BY 1),
     sta AS (SELECT s.neighborhood_name, COUNT(DISTINCT s.station_id) AS stations,
                    COUNT(DISTINCT l.value::STRING) AS lines
             FROM {{ ref('mbta_stations') }} s, LATERAL FLATTEN(input => s.lines) l GROUP BY 1),
     food AS (SELECT neighborhood_name, COUNT(*) AS food_places FROM {{ ref('food_establishments') }} GROUP BY 1),
     acs AS (SELECT MAX(TRY_TO_NUMBER(REGEXP_SUBSTR(source_file, 'suffolk_([0-9]{4})_', 1, 1, 'e', 1))) AS acs_year
             FROM {{ source('bronze', 'RAW_CENSUS_ACS') }})
SELECT n.neighborhood_key                         AS neighborhood_key,
       {{ date_key('CURRENT_DATE()') }}           AS snapshot_date_key,
       acs.acs_year                               AS acs_year,
       COALESCE(res.residents, 0)                 AS residents,
       COALESCE(res.age_18_34, 0)                 AS residents_18_34,
       res.median_income                          AS median_household_income,
       COALESCE(col.colleges, 0)                  AS college_count,
       COALESCE(col.students, 0)                  AS students_nearby,
       COALESCE(sta.stations, 0)                  AS transit_station_count,
       COALESCE(sta.lines, 0)                     AS transit_line_count,
       COALESCE(food.food_places, 0)              AS food_establishment_count
FROM {{ ref('dim_neighborhood') }} n
CROSS JOIN acs
LEFT JOIN res  ON res.neighborhood_name  = n.neighborhood_name
LEFT JOIN col  ON col.neighborhood_name  = n.neighborhood_name
LEFT JOIN sta  ON sta.neighborhood_name  = n.neighborhood_name
LEFT JOIN food ON food.neighborhood_name = n.neighborhood_name
WHERE n.neighborhood_key <> -1
