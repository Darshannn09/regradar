-- SCD Type 2: no version ends before it starts. Returns the offending rows.
SELECT cfr_part_key, cfr_citation, valid_from, valid_to
FROM {{ ref('dim_cfr_part') }}
WHERE valid_to < valid_from
