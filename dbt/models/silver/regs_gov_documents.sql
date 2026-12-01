-- Regulations.gov documents (comment dates converted to Eastern time, which is how deadlines are set)
SELECT
  payload:id::STRING                                   AS regs_gov_id,
  payload:frDocNum::STRING                             AS fr_doc_num,
  payload:docketId::STRING                             AS docket_id,
  payload:agencyId::STRING                             AS agency_id,
  payload:documentType::STRING                         AS document_type,
  payload:title::STRING                                AS title,
  CONVERT_TIMEZONE('America/New_York', TRY_TO_TIMESTAMP_TZ(payload:postedDate::STRING))::DATE       AS posted_date,
  CONVERT_TIMEZONE('America/New_York', TRY_TO_TIMESTAMP_TZ(payload:commentStartDate::STRING))::DATE AS comment_start_date,
  CONVERT_TIMEZONE('America/New_York', TRY_TO_TIMESTAMP_TZ(payload:commentEndDate::STRING))::DATE   AS comment_end_date,
  COALESCE(payload:openForComment::BOOLEAN, FALSE)     AS open_for_comment,
  loaded_at
FROM {{ source('bronze', 'RAW_REGULATIONS_GOV') }}
QUALIFY ROW_NUMBER() OVER (PARTITION BY payload:id::STRING ORDER BY loaded_at DESC) = 1
