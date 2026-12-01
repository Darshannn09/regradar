-- Federal bills
SELECT
  payload:congress::STRING || '-' || payload:type::STRING || '-' || payload:number::STRING AS bill_id,
  payload:congress::NUMBER                             AS congress,
  payload:type::STRING                                 AS bill_type,
  payload:number::STRING                               AS bill_number,
  payload:title::STRING                                AS title,
  payload:originChamber::STRING                        AS origin_chamber,
  TRY_TO_DATE(payload:latestAction:actionDate::STRING) AS latest_action_date,
  payload:latestAction:text::STRING                    AS latest_action_text,
  TRY_TO_DATE(LEFT(payload:updateDate::STRING, 10))    AS update_date,
  payload:url::STRING                                  AS bill_url,
  REGEXP_INSTR(LOWER(payload:title::STRING),
    'small business|restaurant|construction|retail|worker|wage|osha|food|employer|tax credit') > 0
                                                       AS is_small_business_relevant
FROM {{ source('bronze', 'RAW_CONGRESS') }}
QUALIFY ROW_NUMBER() OVER (PARTITION BY bill_id ORDER BY loaded_at DESC) = 1
