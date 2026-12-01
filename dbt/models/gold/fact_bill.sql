SELECT d.bill_key                               AS bill_key,
       1                                        AS jurisdiction_key,
       {{ date_key('b.latest_action_date') }}   AS latest_action_date_key,
       {{ date_key('b.update_date') }}          AS update_date_key,
       b.is_small_business_relevant             AS is_small_business_relevant,
       1                                        AS bill_count
FROM {{ ref('bills') }} b
JOIN {{ ref('dim_bill') }} d ON d.bill_id = LEFT(b.bill_id, 50)
UNION ALL                                             -- Massachusetts bills: jurisdiction 2
SELECT d.bill_key, 2, {{ date_key('m.latest_action_date') }}, {{ date_key('m.status_date') }},
       m.is_small_business_relevant, 1
FROM {{ ref('ma_bills') }} m
JOIN {{ ref('dim_bill') }} d ON d.bill_id = LEFT(m.bill_id, 50)
