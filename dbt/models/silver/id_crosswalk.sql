-- The ID crosswalk: every identifier for each rule, in one place
WITH rins AS (SELECT document_number, ARRAY_AGG(DISTINCT rin) AS rins FROM {{ ref('rule_rins') }} GROUP BY 1),
     dk   AS (SELECT document_number, ARRAY_AGG(DISTINCT docket_id) AS docket_ids FROM {{ ref('rule_dockets') }} GROUP BY 1),
     cfr  AS (SELECT document_number, ARRAY_AGG(DISTINCT cfr_citation) AS cfr_citations FROM {{ ref('rule_cfr_parts') }} GROUP BY 1),
     rg   AS (SELECT fr_doc_num, ARRAY_AGG(DISTINCT regs_gov_id) AS regs_gov_ids,
                     MIN(comment_start_date) AS comment_start_date, MAX(comment_end_date) AS comment_end_date,
                     BOOLOR_AGG(open_for_comment) AS open_for_comment
              FROM {{ ref('regs_gov_documents') }} WHERE fr_doc_num IS NOT NULL GROUP BY 1)
SELECT r.document_number, r.document_type, r.publication_date,
       rins.rins, dk.docket_ids, cfr.cfr_citations, rg.regs_gov_ids,
       rg.comment_start_date, rg.comment_end_date,
       COALESCE(rg.open_for_comment, FALSE) AS open_for_comment,
       rg.fr_doc_num IS NOT NULL            AS matched_to_regs_gov
FROM {{ ref('rules') }} r
LEFT JOIN rins ON rins.document_number = r.document_number
LEFT JOIN dk   ON dk.document_number   = r.document_number
LEFT JOIN cfr  ON cfr.document_number  = r.document_number
LEFT JOIN rg   ON rg.fr_doc_num        = r.document_number
