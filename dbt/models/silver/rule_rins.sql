-- Rule <-> RIN, with a format check (catches entries like OMB control numbers)
SELECT DISTINCT
  r.payload:document_number::STRING                    AS document_number,
  n.value::STRING                                      AS rin,
  REGEXP_LIKE(n.value::STRING, '[0-9]{4}-[A-Z]{2}[0-9A-Z]{2}') AS is_valid_format
FROM {{ source('bronze', 'RAW_FEDERAL_REGISTER') }} r,
     LATERAL FLATTEN(input => r.payload:regulation_id_numbers) n
