SELECT -1 AS bill_key, 'UNKNOWN' AS bill_id, NULL AS session_name, NULL AS bill_type, NULL AS bill_number,
       'Unknown bill' AS title, NULL AS origin_chamber, NULL AS latest_action_text, NULL AS bill_url
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY bill_id), LEFT(bill_id, 50), session_name, LEFT(bill_type, 10),
       LEFT(bill_number, 20), LEFT(title, 4000), LEFT(origin_chamber, 20), LEFT(latest_action_text, 4000),
       LEFT(bill_url, 1000)
FROM (
  SELECT bill_id, congress || 'th Congress' AS session_name, bill_type, bill_number, title,
         origin_chamber, latest_action_text, bill_url
  FROM {{ ref('bills') }}
  UNION ALL                                           -- Massachusetts bills (LegiScan)
  SELECT bill_id, 'MA ' || session_name, bill_type, bill_number, title,
         NULL, latest_action_text, bill_url
  FROM {{ ref('ma_bills') }}
)
