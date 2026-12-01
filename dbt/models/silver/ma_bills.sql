-- Massachusetts bills from LegiScan (getMasterList)
SELECT
  'MA-' || payload:session_id::STRING || '-' || payload:number::STRING AS bill_id,
  payload:bill_id::NUMBER                              AS legiscan_bill_id,
  payload:session_name::STRING                         AS session_name,
  payload:number::STRING                               AS bill_number,
  REGEXP_SUBSTR(payload:number::STRING, '^[A-Z]+')     AS bill_type,
  payload:title::STRING                                AS title,
  payload:description::STRING                          AS description,
  payload:status::NUMBER                               AS status_code,
  TRY_TO_DATE(payload:status_date::STRING)             AS status_date,
  TRY_TO_DATE(payload:last_action_date::STRING)        AS latest_action_date,
  payload:last_action::STRING                          AS latest_action_text,
  payload:url::STRING                                  AS bill_url,
  payload:change_hash::STRING                          AS change_hash,
  REGEXP_INSTR(LOWER(COALESCE(payload:title::STRING, '') || ' ' || COALESCE(payload:description::STRING, '')),
    'small business|restaurant|construction|retail|minimum wage|sick time|employer|food|license') > 0
                                                       AS is_small_business_relevant
FROM {{ source('bronze', 'RAW_MA_BILLS') }}
WHERE payload:bill_id::STRING IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY payload:bill_id::NUMBER ORDER BY loaded_at DESC) = 1
