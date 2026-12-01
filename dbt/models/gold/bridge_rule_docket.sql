SELECT DISTINCT r.rule_key, d.docket_key
FROM {{ ref('rule_dockets') }} rd
JOIN {{ ref('dim_rule') }} r   ON r.document_number = rd.document_number AND r.source_system = 'Federal Register'
JOIN {{ ref('dim_docket') }} d ON d.docket_id = LEFT(rd.docket_id, 100)
