-- Rule <-> agency (many-to-many), keeping the listed order (1 = primary)
SELECT
  r.payload:document_number::STRING                    AS document_number,
  a.index + 1                                          AS agency_order,
  a.value:id::NUMBER                                   AS fr_agency_id,
  COALESCE(a.value:slug::STRING,
           LOWER(REGEXP_REPLACE(COALESCE(a.value:name::STRING, a.value:raw_name::STRING), '[^A-Za-z]+', '-')))
                                                       AS agency_slug,
  COALESCE(a.value:name::STRING, a.value:raw_name::STRING) AS agency_name,
  a.value:parent_id::NUMBER                            AS parent_fr_agency_id
FROM {{ source('bronze', 'RAW_FEDERAL_REGISTER') }} r,
     LATERAL FLATTEN(input => r.payload:agencies) a
QUALIFY ROW_NUMBER() OVER (PARTITION BY document_number, agency_slug ORDER BY a.index) = 1
