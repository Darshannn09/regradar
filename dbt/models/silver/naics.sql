-- NAICS with the hierarchy flattened. Some sectors are ranges (31-33, 44-45, 48-49).
WITH n AS (
  SELECT
    payload:naics_code::STRING                         AS naics_code,
    payload:naics_title::STRING                        AS naics_title,
    TRY_TO_NUMBER(payload:level::STRING)               AS naics_level,
    NULLIF(payload:demo_industry::STRING, '')          AS demo_industry
  FROM {{ source('bronze', 'RAW_NAICS') }}
),
s AS (
  SELECT n.*,
         CASE LEFT(naics_code, 2)
           WHEN '31' THEN '31-33' WHEN '32' THEN '31-33' WHEN '33' THEN '31-33'
           WHEN '44' THEN '44-45' WHEN '45' THEN '44-45'
           WHEN '48' THEN '48-49' WHEN '49' THEN '48-49'
           ELSE LEFT(naics_code, 2) END                AS sector_code
  FROM n
)
SELECT s.naics_code, s.naics_title, s.naics_level, s.sector_code,
       sec.naics_title                                 AS sector_title,
       IFF(s.naics_level >= 3, LEFT(s.naics_code, 3), NULL) AS subsector_code,
       IFF(s.naics_level >= 4, LEFT(s.naics_code, 4), NULL) AS industry_group_code,
       s.demo_industry,
       '2022'                                          AS naics_version
FROM s
LEFT JOIN n sec ON sec.naics_code = s.sector_code
