"""Rule Retrieval: hybrid search over every rule, ranked inside Snowflake.

score = w_vector * cosine(query, rule)          meaning   (sentence-transformers + VECTOR)
      + w_keyword * share of query words found   exact words (title + abstract)
      + w_industry * industry tag relevance       our Kimball bridge (BRIDGE_RULE_INDUSTRY)

    python -m regradar_core.ai.search "food safety rules for a cafe" --naics 722515
"""
import argparse
import re
from datetime import date, datetime
from decimal import Decimal

from . import db
from .config import EMBED_MODEL, SEARCH_WEIGHTS
from .embeddings import VECTOR_PARAM_SQL, embed_one, to_sql_vector

STOP = set("""about above after again against also apply applies business businesses could does
doing from have into just like more most must need needs only other over rule rules should some
such than that their them then there these they this those under very want what when where which
while will with would your regulation regulations small company open opening start""".split())


def keywords(text, max_terms=6):
    seen, out = set(), []
    for w in re.findall(r"[a-z]{4,}", (text or "").lower()):
        if w not in STOP and w not in seen:
            seen.add(w)
            out.append(w)
    return out[:max_terms]


def plain(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def industry_title(naics_code, cur=None):
    rows = db.query("SELECT naics_title FROM REGRADAR_DB.GOLD.DIM_INDUSTRY WHERE naics_code = %(n)s LIMIT 1",
                    {"n": naics_code}, cur)
    return rows[0]["naics_title"] if rows else None


def match(naics_code=None, text=None, limit=20, weights=None, cur=None, source=None):
    """Top rules for a business (naics_code) and/or free text. Returns a list of dicts."""
    w_vec, w_kw, w_ind = weights or SEARCH_WEIGHTS
    if not text and naics_code:
        text = industry_title(naics_code, cur) or naics_code
    if not text:
        return []

    terms = keywords(text)
    params = {"qv": to_sql_vector(embed_one(text)), "lim": int(limit), "model": EMBED_MODEL,
              "naics": naics_code or ""}
    params.update({f"k{i}": t for i, t in enumerate(terms)})
    params["src"] = source or ""
    kw_expr = " + ".join(f"IFF(CONTAINS(t.txt, %(k{i})s), 1, 0)" for i in range(len(terms))) or "0"
    ind_filter = ("IFF(CONTAINS(i.naics_code, '-'), "
                  "LEFT(%(naics)s, 2) BETWEEN SPLIT_PART(i.naics_code, '-', 1) AND SPLIT_PART(i.naics_code, '-', 2), "
                  "STARTSWITH(%(naics)s, i.naics_code))") if naics_code else "FALSE"
    url_col = db.pick("GOLD", "DIM_RULE", ["HTML_URL", "URL", "SOURCE_URL"])
    type_col = db.pick("GOLD", "DIM_RULE", ["DOCUMENT_TYPE", "RULE_TYPE"])

    rows = db.query(f"""
        WITH q AS (SELECT {VECTOR_PARAM_SQL} AS v),
        vec AS (
            SELECT c.document_number,
                   MAX(VECTOR_COSINE_SIMILARITY(c.embedding, q.v)) AS vec_score,
                   MAX_BY(c.chunk_text, VECTOR_COSINE_SIMILARITY(c.embedding, q.v)) AS snippet
            FROM REGRADAR_DB.AI.RULE_CHUNKS c, q
            WHERE c.model = %(model)s AND c.document_number IS NOT NULL{" AND c.source_system = %(src)s" if source else ""}
            GROUP BY c.document_number),
        t AS (
            SELECT document_number, LOWER(COALESCE(title, '') || ' ' || COALESCE(abstract, '')) AS txt
            FROM REGRADAR_DB.SILVER.RULES),
        kw AS (SELECT t.document_number, ({kw_expr}) / {max(len(terms), 1)} AS kw_score FROM t),
        ind AS (
            SELECT r.document_number, MAX(bi.relevance_score) AS ind_score
            FROM REGRADAR_DB.GOLD.BRIDGE_RULE_INDUSTRY bi
            JOIN REGRADAR_DB.GOLD.DIM_INDUSTRY i ON i.industry_key = bi.industry_key
            JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.rule_key = bi.rule_key
            WHERE {ind_filter}
            GROUP BY r.document_number),
        ranked AS (
            SELECT v.document_number, v.vec_score, v.snippet,
                   COALESCE(k.kw_score, 0) AS kw_score, COALESCE(ind.ind_score, 0) AS ind_score,
                   {w_vec} * v.vec_score + {w_kw} * COALESCE(k.kw_score, 0)
                     + {w_ind} * COALESCE(ind.ind_score, 0) AS score
            FROM vec v
            LEFT JOIN kw k ON k.document_number = v.document_number
            LEFT JOIN ind ON ind.document_number = v.document_number
            ORDER BY score DESC, v.vec_score DESC, v.document_number  -- deterministic ties
            LIMIT %(lim)s)
        SELECT ranked.document_number, ranked.score, ranked.vec_score, ranked.kw_score, ranked.ind_score,
               LEFT(ranked.snippet, 600) AS snippet,
               r.rule_key, r.title, r.source_system,
               {f"r.{type_col}" if type_col else "NULL"} AS document_type,
               {f"r.{url_col}" if url_col else "NULL"} AS url,
               a.agency_name AS agency, j.jurisdiction_name AS jurisdiction,
               pd.full_date AS published, cd.full_date AS comment_deadline,
               f.is_open_for_comment AS open_for_comment
        FROM ranked
        JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.document_number = ranked.document_number
        LEFT JOIN REGRADAR_DB.GOLD.FACT_RULE f ON f.rule_key = r.rule_key
        LEFT JOIN REGRADAR_DB.GOLD.DIM_AGENCY a ON a.agency_key = f.primary_agency_key
        LEFT JOIN REGRADAR_DB.GOLD.DIM_JURISDICTION j ON j.jurisdiction_key = f.jurisdiction_key
        LEFT JOIN REGRADAR_DB.GOLD.DIM_DATE pd
               ON pd.date_key = f.publication_date_key AND f.publication_date_key <> -1
        LEFT JOIN REGRADAR_DB.GOLD.DIM_DATE cd
               ON cd.date_key = f.comment_end_date_key AND f.comment_end_date_key <> -1
        ORDER BY ranked.score DESC, ranked.vec_score DESC, ranked.document_number""", params, cur)
    out = []
    for r in rows:
        r = {k: plain(v) for k, v in r.items()}
        for k in ("score", "vec_score", "kw_score", "ind_score"):
            r[k] = round(float(r[k] or 0), 4)
        out.append(r)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="*", default=["food safety rules for a cafe"])
    ap.add_argument("--naics", default=None)
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()
    for i, r in enumerate(match(args.naics, " ".join(args.text), args.limit), 1):
        print(f"{i:>2}. {r['score']:.3f} (vec {r['vec_score']:.2f} kw {r['kw_score']:.2f} "
              f"ind {r['ind_score']:.2f})  {r['document_number']:<12} {(r['title'] or '')[:70]}  "
              f"[{r['agency'] or r['jurisdiction']}]")
