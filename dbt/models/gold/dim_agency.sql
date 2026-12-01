SELECT -1 AS agency_key, NULL AS fr_agency_id, 'unknown' AS agency_slug, 'Unknown agency' AS agency_name,
       NULL AS agency_acronym, NULL AS parent_agency_name
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY agency_slug), fr_agency_id, LEFT(agency_slug, 200), LEFT(agency_name, 500),
       LEFT(agency_acronym, 20), LEFT(parent_agency_name, 500)
FROM {{ ref('agencies') }}
