-- Every day from 1990 to 2035 (eCFR history goes back decades; effective dates go into the future)
SELECT -1 AS date_key, NULL AS full_date, NULL AS year, NULL AS quarter, NULL AS month, 'Unknown' AS month_name,
       NULL AS day_of_month, NULL AS day_of_week, 'Unknown' AS day_name, NULL AS is_weekend, NULL AS federal_fiscal_year
UNION ALL
SELECT {{ date_key('d') }}, d, YEAR(d), QUARTER(d), MONTH(d), TO_CHAR(d, 'MMMM'), DAY(d),
       DAYOFWEEKISO(d), DAYNAME(d), DAYOFWEEKISO(d) >= 6,
       IFF(MONTH(d) >= 10, YEAR(d) + 1, YEAR(d))           -- federal fiscal year starts October 1
FROM (SELECT DATEADD(day, ROW_NUMBER() OVER (ORDER BY SEQ4()) - 1, '1990-01-01'::DATE) AS d
      FROM TABLE(GENERATOR(ROWCOUNT => 17000)))
WHERE d <= '2035-12-31'
