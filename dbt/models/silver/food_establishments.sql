{% if target.name == 'prod' %}
{{ config(post_hook="ALTER TABLE {{ this }} MODIFY COLUMN address SET MASKING POLICY REGRADAR_DB.GOVERNANCE.MASK_ADDRESS") }}
{% endif %}
-- Food establishments. Industry is mapped roughly: retail food -> 4451 (grocery), everything else -> 7225 (eating places)
WITH f AS (
  SELECT
    COALESCE(NULLIF(payload:licenseno::STRING, ''),
             MD5(COALESCE(payload:businessname::STRING, '') || '|' || COALESCE(payload:address::STRING, '')))
                                                       AS establishment_id,
    payload:businessname::STRING                       AS business_name,
    NULLIF(payload:dbaname::STRING, '')                AS dba_name,
    payload:address::STRING                            AS address,
    LPAD(NULLIF(SPLIT_PART(payload:zip::STRING, '.', 1), ''), 5, '0') AS zip_code,
    payload:licstatus::STRING                          AS license_status,
    payload:licensecat::STRING                         AS license_category,
    payload:descript::STRING                           AS description,
    TRY_TO_DATE(LEFT(payload:license_add_dt_tm::STRING, 10)) AS license_added_date,
    TRY_TO_DOUBLE(COALESCE(payload:latitude::STRING, payload:lat::STRING, payload:y::STRING))  AS lat,
    TRY_TO_DOUBLE(COALESCE(payload:longitude::STRING, payload:long::STRING, payload:lon::STRING, payload:x::STRING)) AS lon
  FROM {{ source('bronze', 'RAW_BOSTON_FOOD_LICENSES') }}
)
SELECT f.*,
       IFF(f.description ILIKE '%retail%', '4451', '7225') AS naics_code,
       n.neighborhood_name
FROM f
LEFT JOIN {{ ref('neighborhoods') }} n
  ON f.lat BETWEEN 42.2 AND 42.5 AND ST_CONTAINS(n.geog, ST_MAKEPOINT(f.lon, f.lat))
QUALIFY ROW_NUMBER() OVER (PARTITION BY f.establishment_id ORDER BY n.neighborhood_name) = 1
