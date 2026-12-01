-- Current full text of each CFR part (kept for chunking and search later)
SELECT
  payload:cfr_title::NUMBER                            AS cfr_title,
  payload:cfr_part::STRING                             AS cfr_part,
  payload:cfr_title::STRING || ' CFR ' || payload:cfr_part::STRING AS cfr_citation,
  TRY_TO_DATE(payload:as_of::STRING)                   AS text_as_of,
  payload:xml::STRING                                  AS xml_text,
  LENGTH(payload:xml::STRING)                          AS characters
FROM {{ source('bronze', 'RAW_ECFR') }}
