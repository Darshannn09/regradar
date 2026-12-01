-- One row per Federal Register document (latest load wins if duplicated)
SELECT
  payload:document_number::STRING                      AS document_number,
  payload:title::STRING                                AS title,
  payload:type::STRING                                 AS document_type,
  payload:action::STRING                               AS action,
  payload:abstract::STRING                             AS abstract,
  TRY_TO_DATE(payload:publication_date::STRING)        AS publication_date,
  TRY_TO_DATE(payload:effective_on::STRING)            AS effective_date,
  TRY_TO_DATE(payload:comments_close_on::STRING)       AS comments_close_date,
  COALESCE(payload:significant::BOOLEAN, FALSE)        AS is_significant,
  payload:regulation_id_numbers[0]::STRING             AS primary_rin,
  COALESCE(ARRAY_SIZE(payload:regulation_id_numbers), 0) AS rin_count,
  COALESCE(ARRAY_SIZE(payload:docket_ids), 0)          AS docket_count,
  COALESCE(ARRAY_SIZE(payload:cfr_references), 0)      AS cfr_reference_count,
  COALESCE(ARRAY_SIZE(payload:agencies), 0)            AS agency_count,
  payload:topics                                       AS topics,
  payload:html_url::STRING                             AS html_url,
  payload:raw_text_url::STRING                         AS raw_text_url,
  loaded_at
FROM {{ source('bronze', 'RAW_FEDERAL_REGISTER') }}
WHERE payload:document_number IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY payload:document_number::STRING ORDER BY loaded_at DESC) = 1
