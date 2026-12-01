-- Rule <-> docket
SELECT DISTINCT
  r.payload:document_number::STRING                    AS document_number,
  d.value::STRING                                      AS docket_id
FROM {{ source('bronze', 'RAW_FEDERAL_REGISTER') }} r,
     LATERAL FLATTEN(input => r.payload:docket_ids) d
