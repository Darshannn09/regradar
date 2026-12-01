-- SCD Type 2: one row per version for the 6 parts with eCFR history,
-- one always-current row for every other part that rules reference
WITH v AS (
  SELECT DISTINCT cfr_title, LEFT(cfr_part, 20) AS cfr_part, LEFT(cfr_citation, 30) AS cfr_citation,
         version_date AS valid_from
  FROM {{ ref('cfr_versions') }} WHERE version_date IS NOT NULL
),
versioned AS (
  SELECT cfr_title, cfr_part, cfr_citation,
         CASE cfr_citation
           WHEN '21 CFR 117'  THEN 'Current good manufacturing practice and preventive controls for human food'
           WHEN '21 CFR 101'  THEN 'Food labeling'
           WHEN '29 CFR 1910' THEN 'Occupational safety and health standards'
           WHEN '29 CFR 1926' THEN 'Safety and health regulations for construction'
           WHEN '29 CFR 516'  THEN 'Records to be kept by employers'
           WHEN '40 CFR 82'   THEN 'Protection of stratospheric ozone'
         END AS part_name,
         valid_from,
         COALESCE(DATEADD(day, -1, LEAD(valid_from) OVER (PARTITION BY cfr_citation ORDER BY valid_from)),
                  '9999-12-31'::DATE) AS valid_to,
         LEAD(valid_from) OVER (PARTITION BY cfr_citation ORDER BY valid_from) IS NULL AS is_current
  FROM v
),
unversioned AS (
  SELECT DISTINCT rc.cfr_title, LEFT(rc.cfr_part, 20) AS cfr_part, LEFT(rc.cfr_citation, 30) AS cfr_citation,
         NULL AS part_name, '1900-01-01'::DATE AS valid_from, '9999-12-31'::DATE AS valid_to, TRUE AS is_current
  FROM {{ ref('rule_cfr_parts') }} rc
  WHERE LEFT(rc.cfr_citation, 30) NOT IN (SELECT cfr_citation FROM v)
),
all_parts AS (
  SELECT * FROM versioned
  UNION ALL
  SELECT * FROM unversioned
)
SELECT -1 AS cfr_part_key, NULL AS cfr_title, NULL AS cfr_part, 'Unknown' AS cfr_citation, NULL AS part_name,
       NULL AS valid_from, NULL AS valid_to, NULL AS is_current
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY cfr_title, cfr_part, valid_from), cfr_title, cfr_part, cfr_citation,
       part_name, valid_from, valid_to, is_current
FROM all_parts
