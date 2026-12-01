-- Factless fact: one row per licensed food establishment
SELECT LEFT(f.establishment_id, 50)              AS establishment_id,
       COALESCE(n.neighborhood_key, -1)          AS neighborhood_key,
       COALESCE(z.zip_key, -1)                   AS zip_key,
       COALESCE(i.industry_key, -1)              AS industry_key,
       {{ date_key('f.license_added_date') }}    AS license_added_date_key,
       LEFT(f.business_name, 500)                AS business_name,
       f.lat                                     AS latitude,
       f.lon                                     AS longitude,
       1                                         AS establishment_count
FROM {{ ref('food_establishments') }} f
LEFT JOIN {{ ref('dim_neighborhood') }} n ON n.neighborhood_name = f.neighborhood_name
LEFT JOIN {{ ref('dim_zip') }} z          ON z.zip_code = f.zip_code
LEFT JOIN {{ ref('dim_industry') }} i     ON i.naics_code = f.naics_code
