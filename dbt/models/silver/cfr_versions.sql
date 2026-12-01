-- eCFR section versions (feeds Type 2 history and the CFR change fact)
SELECT
  payload:cfr_title::NUMBER                            AS cfr_title,
  payload:cfr_part::STRING                             AS cfr_part,
  payload:cfr_title::STRING || ' CFR ' || payload:cfr_part::STRING AS cfr_citation,
  payload:identifier::STRING                           AS section_identifier,
  payload:name::STRING                                 AS section_name,
  payload:subpart::STRING                              AS subpart,
  payload:type::STRING                                 AS version_type,
  TRY_TO_DATE(payload:date::STRING)                    AS version_date,
  TRY_TO_DATE(payload:amendment_date::STRING)          AS amendment_date,
  TRY_TO_DATE(payload:issue_date::STRING)              AS issue_date,
  COALESCE(payload:substantive::BOOLEAN, FALSE)        AS is_substantive,
  COALESCE(payload:removed::BOOLEAN, FALSE)            AS is_removed
FROM {{ source('bronze', 'RAW_ECFR_VERSIONS') }}
