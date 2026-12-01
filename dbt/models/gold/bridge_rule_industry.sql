-- Baseline industry tagging: precise CFR-part rules plus simple keywords.
WITH cfr_map (cfr_citation, naics_code, score) AS (
  SELECT * FROM VALUES
    ('21 CFR 117', '722', 0.9), ('21 CFR 101', '722', 0.8), ('21 CFR 101', '44-45', 0.8),
    ('29 CFR 1926', '23', 0.95), ('29 CFR 1910', '722', 0.7), ('29 CFR 1910', '44-45', 0.7),
    ('29 CFR 1910', '23', 0.7),  ('29 CFR 516', '722', 0.8),  ('29 CFR 516', '44-45', 0.8),
    ('29 CFR 516', '23', 0.8),   ('40 CFR 82', '722', 0.6),   ('40 CFR 82', '44-45', 0.6)
),
keyword_map (pattern, naics_code, score) AS (
  SELECT * FROM VALUES
    ('restaurant', '722', 0.6), ('food service', '722', 0.6), ('food establishment', '722', 0.6),
    ('construction', '23', 0.5), ('contractor', '23', 0.5),
    ('retail', '44-45', 0.5), ('grocery', '44-45', 0.5)
),
tags AS (
  SELECT rc.document_number, m.naics_code, m.score, 'cfr_part' AS method
  FROM {{ ref('rule_cfr_parts') }} rc JOIN cfr_map m ON m.cfr_citation = rc.cfr_citation
  UNION ALL
  SELECT s.document_number, k.naics_code, k.score, 'keyword'
  FROM {{ ref('rules') }} s
  JOIN keyword_map k ON CONTAINS(LOWER(COALESCE(s.title, '') || ' ' || COALESCE(s.abstract, '')), k.pattern)
)
SELECT r.rule_key,
       i.industry_key,
       MAX(t.score)                          AS relevance_score,
       MAX_BY(t.method, t.score)             AS tag_method,
       CURRENT_TIMESTAMP()::TIMESTAMP_NTZ    AS tagged_at
FROM tags t
JOIN {{ ref('dim_rule') }} r     ON r.document_number = t.document_number AND r.source_system = 'Federal Register'
JOIN {{ ref('dim_industry') }} i ON i.naics_code = t.naics_code
GROUP BY r.rule_key, i.industry_key
