-- Massachusetts regulations
SELECT
  payload:citation::STRING                             AS citation,
  payload:source_file::STRING                          AS source_file,
  payload:pages::NUMBER                                AS pages,
  payload:characters::NUMBER                           AS characters,
  payload:text::STRING                                 AS full_text
FROM {{ source('bronze', 'RAW_MA_REGULATIONS') }}
