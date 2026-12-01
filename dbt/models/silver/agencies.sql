-- One row per agency, with its parent and its Regulations.gov acronym
-- (acronym = the agencyId most often seen on matched documents where that agency is primary)
WITH base AS (
  SELECT agency_slug,
         MAX(fr_agency_id)        AS fr_agency_id,
         MAX(agency_name)         AS agency_name,
         MAX(parent_fr_agency_id) AS parent_fr_agency_id
  FROM {{ ref('rule_agencies') }}
  GROUP BY agency_slug
),
acr AS (
  SELECT ra.agency_slug, MODE(rg.agency_id) AS agency_acronym
  FROM {{ ref('rule_agencies') }} ra
  JOIN {{ ref('regs_gov_documents') }} rg ON rg.fr_doc_num = ra.document_number
  WHERE ra.agency_order = 1
  GROUP BY ra.agency_slug
)
SELECT b.agency_slug, b.fr_agency_id, b.agency_name,
       acr.agency_acronym,
       p.agency_name AS parent_agency_name
FROM base b
LEFT JOIN acr ON acr.agency_slug = b.agency_slug
LEFT JOIN base p ON p.fr_agency_id = b.parent_fr_agency_id
