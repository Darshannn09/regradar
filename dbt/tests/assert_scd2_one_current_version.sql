-- SCD Type 2: each CFR part has at most one current version. Returns the offending parts.
SELECT cfr_citation, COUNT(*) AS current_versions
FROM {{ ref('dim_cfr_part') }}
WHERE is_current
GROUP BY cfr_citation
HAVING COUNT(*) > 1
