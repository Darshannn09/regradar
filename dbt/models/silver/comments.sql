-- One row per public comment on an open Regulations.gov document.
-- Commenter names are deliberately left out (personal data); organization and state are kept.
SELECT
  c.value:id::STRING                                            AS comment_id,
  r.payload:document_id::STRING                                 AS document_id,
  r.payload:document_title::STRING                              AS document_title,
  TRY_TO_DATE(LEFT(r.payload:comment_end_date::STRING, 10))     AS comment_end_date,
  r.payload:total_comments::NUMBER                              AS document_total_comments,
  c.value:attributes:title::STRING                              AS comment_title,
  c.value:attributes:comment::STRING                            AS comment_text,
  NULLIF(c.value:attributes:organization::STRING, '')           AS organization,
  NULLIF(c.value:attributes:stateProvinceRegion::STRING, '')    AS state,
  TRY_TO_TIMESTAMP_TZ(c.value:attributes:postedDate::STRING)    AS posted_at,
  r.loaded_at
FROM {{ source('bronze', 'RAW_REGS_COMMENTS') }} r,
     LATERAL FLATTEN(input => r.payload:comments) c
QUALIFY ROW_NUMBER() OVER (PARTITION BY comment_id ORDER BY r.loaded_at DESC) = 1