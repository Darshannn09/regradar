-- Accumulating snapshot: one row per rule with its milestone dates
SELECT r.rule_key                                                         AS rule_key,
       COALESCE(pa.agency_key, -1)                                        AS primary_agency_key,
       1                                                                  AS jurisdiction_key,
       {{ date_key('s.publication_date') }}                               AS publication_date_key,
       {{ date_key('s.effective_date') }}                                 AS effective_date_key,
       {{ date_key('cw.comment_start_date') }}                            AS comment_start_date_key,
       {{ date_key('COALESCE(cw.comment_end_date, s.comments_close_date)') }} AS comment_end_date_key,
       DATEDIFF(day, s.publication_date, s.effective_date)               AS days_publication_to_effective,
       DATEDIFF(day, COALESCE(cw.comment_start_date, s.publication_date),
                     COALESCE(cw.comment_end_date, s.comments_close_date)) AS comment_period_days,
       s.agency_count                                                     AS agency_count,
       s.cfr_reference_count                                              AS cfr_part_count,
       s.docket_count                                                     AS docket_count,
       s.rin_count > 0                                                    AS has_rin,
       COALESCE(cw.open_for_comment, FALSE)
         OR COALESCE(COALESCE(cw.comment_end_date, s.comments_close_date) >= CURRENT_DATE(), FALSE)
                                                                          AS is_open_for_comment,
       COALESCE(cw.matched_to_regs_gov, FALSE)                            AS matched_to_regulations_gov,
       1                                                                  AS rule_count
FROM {{ ref('rules') }} s
JOIN {{ ref('dim_rule') }} r ON r.document_number = s.document_number AND r.source_system = 'Federal Register'
LEFT JOIN {{ ref('id_crosswalk') }} cw ON cw.document_number = s.document_number
LEFT JOIN (SELECT ra.document_number, a.agency_key
           FROM {{ ref('rule_agencies') }} ra
           JOIN {{ ref('dim_agency') }} a ON a.agency_slug = LEFT(ra.agency_slug, 200)
           WHERE ra.agency_order = 1) pa ON pa.document_number = s.document_number
UNION ALL
SELECT r.rule_key, -1, 2, -1, -1, -1, -1, NULL, NULL, 0, 0, 0, FALSE, FALSE, FALSE, 1
FROM {{ ref('dim_rule') }} r WHERE r.source_system = 'mass.gov'
