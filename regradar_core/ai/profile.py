"""Profile Matcher: plain-English business description -> NAICS industry code.

Searches AI.NAICS_INDEX_EMB (the Census NAICS Index File: ~20,000 everyday business terms,
plus official 6-digit titles), so "cafe" can match "coffee shops" even with no shared words.

    python -m regradar_core.ai.profile "I want to open a cafe in Fenway"
"""
import re
import sys

from . import db
from .embeddings import VECTOR_PARAM_SQL, embed_one, to_sql_vector

BUSINESS_RE = re.compile(
    r"\b(?:open|opening|run|running|own|owning|start|starting|operate|operating|have)\s+"
    r"(?:a|an|my|our)?\s*([a-z][a-z \-&']{2,60}?)"
    r"(?=\s+(?:in|at|near|on|for|which|that|and|business)\b|[,.?!]|$)")


def business_phrase(text):
    """'I want to open a cafe in Fenway' -> 'cafe'. Falls back to the whole text."""
    m = BUSINESS_RE.search((text or "").lower())
    return m.group(1).strip() if m else (text or "").strip()


FOOD_SERVICE_CUES = re.compile(r"\b(cafe|café|coffee shop|restaurant|diner|bar|food truck)\b", re.I)
MAKER_CUES = re.compile(r"\b(factory|manufactur\w*|make|making|produce|producing|plant|wholesale)\b", re.I)
RETAIL_CUES = re.compile(r"\b(shop|store|boutique|retail\w*|sell|selling|outlet)\b", re.I)


SHOP_WORDS = re.compile(r"\b(shops?|boutique|outlet)\b", re.I)


def _sector_bonus(code, text):
    """Business words hint at the sector: 'shop' -> retail, 'factory' -> manufacturing, 'cafe' -> food service."""
    s2 = (code or "")[:2]
    if FOOD_SERVICE_CUES.search(text):
        return 0.08 if s2 == "72" else 0.0
    if MAKER_CUES.search(text):
        return 0.08 if s2 in ("31", "32", "33") else 0.0
    if RETAIL_CUES.search(text):
        return 0.08 if s2 in ("44", "45") else (-0.04 if s2 in ("31", "32", "33") else 0.0)
    return 0.0


def profile(business_text, top_k=3, cur=None):
    phrase = business_phrase(business_text)
    rows = db.query(f"""
        WITH q AS (SELECT {VECTOR_PARAM_SQL} AS v)
        SELECT e.naics_code, e.description, VECTOR_COSINE_SIMILARITY(e.embedding, q.v) AS sim
        FROM REGRADAR_DB.AI.NAICS_INDEX_EMB e, q
        ORDER BY sim DESC
        LIMIT 80""", {"qv": to_sql_vector(embed_one(phrase))}, cur)
    store_phrase = SHOP_WORDS.sub("store", phrase)
    if store_phrase != phrase:  # NAICS terms say "stores"; people say "shop"
        rows += db.query(f"""
            WITH q AS (SELECT {VECTOR_PARAM_SQL} AS v)
            SELECT e.naics_code, e.description, VECTOR_COSINE_SIMILARITY(e.embedding, q.v) AS sim
            FROM REGRADAR_DB.AI.NAICS_INDEX_EMB e, q
            ORDER BY sim DESC
            LIMIT 80""", {"qv": to_sql_vector(embed_one(store_phrase))}, cur)

    best, seen = {}, set()
    for r in rows:  # vote by code: best similarity, small bonus for several matching index terms
        b = best.setdefault(r["naics_code"], {"naics_code": r["naics_code"], "sim": -1.0,
                                              "hits": 0, "matched_on": None})
        key = (r["naics_code"], r["description"])
        if key not in seen:  # the same term can come back from both searches
            seen.add(key)
            b["hits"] += 1
        if float(r["sim"]) > b["sim"]:
            b["sim"], b["matched_on"] = float(r["sim"]), r["description"]
    ranked = sorted(best.values(), key=lambda b: b["sim"] + 0.01 * (b["hits"] - 1)
                    + _sector_bonus(b["naics_code"], business_text), reverse=True)[:top_k]
    if not ranked:
        return {"naics_code": None, "naics_title": None, "confidence": 0.0,
                "business_phrase": phrase, "candidates": []}

    codes = {f"c{i}": b["naics_code"] for i, b in enumerate(ranked)}
    titles = {r["naics_code"]: r["naics_title"] for r in db.query(
        "SELECT naics_code, naics_title FROM REGRADAR_DB.GOLD.DIM_INDUSTRY WHERE naics_code IN ("
        + ", ".join(f"%({k})s" for k in codes) + ")", codes, cur)}
    candidates = [{"naics_code": b["naics_code"], "naics_title": titles.get(b["naics_code"]),
                   "confidence": round(b["sim"], 3), "matched_on": b["matched_on"]} for b in ranked]
    top = candidates[0]
    return {**top, "business_phrase": phrase, "candidates": candidates}


if __name__ == "__main__":
    text = " ".join(sys.argv[1:]) or "I want to open a cafe in Fenway"
    p = profile(text)
    print(f"business phrase: {p['business_phrase']!r}")
    for c in p["candidates"]:
        print(f"  {c['naics_code']}  {c['naics_title']:<55}  conf {c['confidence']:.3f}  "
              f"(matched: {c['matched_on']})")
