-- Link each rule to the CFR part VERSION in force on its publication date (the Type 2 lookup)
SELECT rule_key, cfr_part_key FROM (
  SELECT r.rule_key, d.cfr_part_key
  FROM {{ ref('rule_cfr_parts') }} rc
  JOIN {{ ref('rules') }} s          ON s.document_number = rc.document_number
  JOIN {{ ref('dim_rule') }} r       ON r.document_number = rc.document_number AND r.source_system = 'Federal Register'
  JOIN {{ ref('dim_cfr_part') }} d   ON d.cfr_citation = LEFT(rc.cfr_citation, 30)
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY r.rule_key, rc.cfr_citation
    ORDER BY IFF(s.publication_date BETWEEN d.valid_from AND d.valid_to, 0, 1), d.is_current DESC) = 1
)
