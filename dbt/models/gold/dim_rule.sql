-- Federal rules plus Massachusetts regulations
SELECT -1 AS rule_key, 'UNKNOWN' AS document_number, 'Unknown rule' AS title, 'Unknown' AS document_type,
       NULL AS action, NULL AS abstract, NULL AS primary_rin, NULL AS is_significant, NULL AS html_url,
       NULL AS source_system
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY source_system, document_number), document_number, title, document_type,
       action, abstract, primary_rin, is_significant, html_url, source_system
FROM (
  SELECT LEFT(document_number, 50) AS document_number, LEFT(title, 2000) AS title,
         LEFT(document_type, 30) AS document_type, LEFT(action, 500) AS action,
         LEFT(abstract, 16000) AS abstract, LEFT(primary_rin, 20) AS primary_rin,
         is_significant, LEFT(html_url, 1000) AS html_url, 'Federal Register' AS source_system
  FROM {{ ref('rules') }}
  UNION ALL
  SELECT citation,
         CASE citation
           WHEN '105 CMR 590' THEN 'State sanitary code: minimum sanitation standards for food establishments'
           WHEN '454 CMR 27'  THEN 'Minimum wage regulations'
           WHEN '940 CMR 33'  THEN 'Earned sick time'
           ELSE citation END,
         'State Regulation', NULL, NULL, NULL, FALSE, NULL, 'mass.gov'
  FROM {{ ref('ma_regulations') }}
)
