SELECT
  LPAD(payload:zip::STRING, 5, '0')                    AS zip_code,
  payload:naics_code::STRING                           AS naics_code,
  payload:industry::STRING                             AS industry,
  TRY_TO_NUMBER(payload:establishments::STRING)        AS establishments,
  TRY_TO_NUMBER(REGEXP_SUBSTR(source_file, 'boston_([0-9]{4})_', 1, 1, 'e', 1)) AS data_year
FROM {{ source('bronze', 'RAW_BUSINESS_PATTERNS') }}
