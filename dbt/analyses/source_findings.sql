-- Informational findings from sql/06 (not pass/fail, so they are an analysis, not a test).
-- Compile with:  dbt compile --select source_findings   then run the SQL in target/compiled/ in Snowsight.
SELECT 'Malformed RINs (e.g. OMB numbers entered as RINs)' AS finding,
       (SELECT COUNT_IF(NOT is_valid_format) FROM {{ ref('rule_rins') }}) AS value
UNION ALL SELECT 'CFR references to a whole title/chapter (no part)',
       (SELECT COUNT(*) FROM {{ source('bronze', 'RAW_FEDERAL_REGISTER') }} r, LATERAL FLATTEN(input => r.payload:cfr_references) c
        WHERE c.value:part::STRING IS NULL OR c.value:title::STRING IS NULL)
UNION ALL SELECT 'Regulations.gov docs matched to a Federal Register rule (%)',
       (SELECT ROUND(100 * COUNT(r.document_number) / COUNT(*), 1)
        FROM {{ ref('regs_gov_documents') }} g LEFT JOIN {{ ref('rules') }} r ON r.document_number = g.fr_doc_num)
UNION ALL SELECT 'Federal Register rules matched to Regulations.gov (%)',
       (SELECT ROUND(100 * COUNT_IF(matched_to_regs_gov) / COUNT(*), 1) FROM {{ ref('id_crosswalk') }})
UNION ALL SELECT 'Food establishments outside Boston neighborhoods',
       (SELECT COUNT_IF(neighborhood_name IS NULL) FROM {{ ref('food_establishments') }})
UNION ALL SELECT 'Rules with an effective date before publication',
       (SELECT COUNT_IF(effective_date < publication_date) FROM {{ ref('rules') }})
