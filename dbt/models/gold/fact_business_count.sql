SELECT z.zip_key                                              AS zip_key,
       i.industry_key                                         AS industry_key,
       {{ date_key('DATE_FROM_PARTS(b.data_year, 1, 1)') }}   AS year_date_key,
       SUM(b.establishments)                                  AS establishments
FROM {{ ref('business_counts') }} b
JOIN {{ ref('dim_zip') }} z      ON z.zip_code = b.zip_code
JOIN {{ ref('dim_industry') }} i ON i.naics_code = b.naics_code
GROUP BY z.zip_key, i.industry_key, b.data_year
