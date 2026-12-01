-- Rule <-> CFR part (only references that name a specific part)
SELECT DISTINCT
  r.payload:document_number::STRING                    AS document_number,
  c.value:title::NUMBER                                AS cfr_title,
  c.value:part::STRING                                 AS cfr_part,
  c.value:title::STRING || ' CFR ' || c.value:part::STRING AS cfr_citation
FROM {{ source('bronze', 'RAW_FEDERAL_REGISTER') }} r,
     LATERAL FLATTEN(input => r.payload:cfr_references) c
-- ::STRING first: a JSON null is not a SQL NULL; this skips references to a whole title or chapter
WHERE c.value:part::STRING IS NOT NULL
  AND c.value:title::STRING IS NOT NULL
