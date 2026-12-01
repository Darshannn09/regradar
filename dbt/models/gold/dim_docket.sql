SELECT -1 AS docket_key, 'UNKNOWN' AS docket_id, NULL AS agency_acronym
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY docket_id), docket_id,
       REGEXP_SUBSTR(docket_id, '^([A-Z]{2,})-', 1, 1, 'e', 1)
FROM (SELECT DISTINCT LEFT(docket_id, 100) AS docket_id FROM {{ ref('rule_dockets') }} WHERE docket_id IS NOT NULL
      UNION
      SELECT DISTINCT LEFT(docket_id, 100) FROM {{ ref('regs_gov_documents') }} WHERE docket_id IS NOT NULL)
