SELECT -1 AS industry_key, 'UNKNOWN' AS naics_code, 'Unknown industry' AS naics_title, NULL AS naics_level,
       NULL AS sector_code, NULL AS sector_title, NULL AS subsector_code, NULL AS industry_group_code,
       NULL AS demo_industry, NULL AS naics_version
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY naics_code), naics_code, LEFT(naics_title, 500), naics_level, sector_code,
       LEFT(sector_title, 500), subsector_code, industry_group_code, demo_industry, naics_version
FROM {{ ref('naics') }}
