-- Transaction fact: one row per section version, linked to the part version it created
SELECT ROW_NUMBER() OVER (ORDER BY v.cfr_citation, v.version_date, v.section_identifier) AS cfr_change_id,
       COALESCE(d.cfr_part_key, -1)          AS cfr_part_key,
       1                                     AS jurisdiction_key,
       {{ date_key('v.version_date') }}      AS change_date_key,
       {{ date_key('v.amendment_date') }}    AS amendment_date_key,
       LEFT(v.section_identifier, 50)        AS section_identifier,
       v.is_substantive                      AS is_substantive,
       v.is_removed                          AS is_removed,
       1                                     AS change_count
FROM {{ ref('cfr_versions') }} v
LEFT JOIN {{ ref('dim_cfr_part') }} d ON d.cfr_citation = LEFT(v.cfr_citation, 30) AND d.valid_from = v.version_date
