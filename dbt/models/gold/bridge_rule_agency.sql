SELECT r.rule_key, a.agency_key, MIN(ra.agency_order) AS agency_order
FROM {{ ref('rule_agencies') }} ra
JOIN {{ ref('dim_rule') }} r   ON r.document_number = ra.document_number AND r.source_system = 'Federal Register'
JOIN {{ ref('dim_agency') }} a ON a.agency_slug = LEFT(ra.agency_slug, 200)
GROUP BY r.rule_key, a.agency_key
