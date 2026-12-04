"""Profile Matcher: plain-English business description -> NAICS industry code.

Searches AI.NAICS_INDEX_EMB (the Census NAICS Index File: ~20,000 everyday business terms,
plus official 6-digit titles), so "cafe" can match "Cafes, limited-service" even with no exact match.

Ranking = best vector similarity per code
        + small bonus for several matching index terms
        + sector hint from the user's words ("shop" -> retail, "factory" -> manufacturing, "cafe" -> food service)

Recall helpers:
  * "shop" is also searched as "store" (NAICS terms say "stores", people say "shop")
  * the local LLM rewrites short business descriptions into NAICS-style words
    ("chocolate store" -> "Candy stores", "Confectionery retailers")

    python -m regradar_core.ai.profile "I want to open a chocolate shop in Roxbury"
"""
import re
import sys

from . import db
from .embeddings import VECTOR_PARAM_SQL, embed_one, to_sql_vector
from .llm import chat_json

BUSINESS_RE = re.compile(
    r"\b(?:open|opening|run|running|own|owning|start|starting|operate|operating|have)\s+"
    r"(?:a|an|my|our)?\s*([a-z][a-z \-&']{2,60}?)"
    r"(?=\s+(?:in|at|near|on|for|from|out|with|using|by|which|that|and|business)\b|[,.?!]|$)")

FOOD_SERVICE_CUES = re.compile(r"\b(cafe|café|coffee shop|restaurant|diner|bar|food truck)\b", re.I)
MAKER_CUES = re.compile(r"\b(factory|manufactur\w*|make|making|produce|producing|plant|wholesale)\b", re.I)
RETAIL_CUES = re.compile(r"\b(shop|store|boutique|retail\w*|sell|selling|outlet)\b", re.I)
SHOP_WORDS = re.compile(r"\b(shops?|boutique|outlet)\b", re.I)

SEARCH_SQL = f"""
    WITH q AS (SELECT {VECTOR_PARAM_SQL} AS v)
    SELECT e.naics_code, e.description, VECTOR_COSINE_SIMILARITY(e.embedding, q.v) AS sim
    FROM REGRADAR_DB.AI.NAICS_INDEX_EMB e, q
    ORDER BY sim DESC
    LIMIT %(lim)s"""


def business_phrase(text):
    """'I want to open a cafe in Fenway' -> 'cafe'. Falls back to the whole text."""
    m = BUSINESS_RE.search((text or "").lower())
    return m.group(1).strip() if m else (text or "").strip()


def _sector_bonus(code, text):
    """Business words hint at the sector: 'shop' -> retail, 'factory' -> manufacturing, 'cafe' -> food service."""
    s2 = (code or "")[:2]
    if FOOD_SERVICE_CUES.search(text):
        return 0.08 if s2 == "72" else 0.0
    if MAKER_CUES.search(text):
        return 0.08 if s2 in ("31", "32", "33") else 0.0
    if RETAIL_CUES.search(text):
        if s2 in ("44", "45"):
            return 0.08
        return -0.04 if s2 in ("31", "32", "33", "42") else 0.0  # not manufacturing or wholesale
    return 0.0


def naics_style_phrases(phrase):
    """Query expansion: describe the business with the generic words the NAICS index uses."""
    try:
        out = chat_json(f"""Rewrite this business as up to 3 short phrases in the style of the US Census NAICS index,
using the generic product category and the kind of business (retail store, manufacturing, restaurant, service).
Example: "sneaker shop" -> ["Shoe stores", "Footwear retailers", "Athletic shoe stores"].
Business: "{phrase}"
Return JSON like {{"phrases": ["...", "..."]}}.""")
        return [str(x)[:80] for x in (out.get("phrases") or []) if str(x).strip()][:3]
    except Exception:  # noqa: BLE001  (Ollama down -> just skip the expansion)
        return []


def _search(text, limit, cur):
    return db.query(SEARCH_SQL, {"qv": to_sql_vector(embed_one(text)), "lim": int(limit)}, cur)


def profile(business_text, top_k=3, cur=None):
    phrase = business_phrase(business_text)
    queries = [(phrase, 80)]
    store_phrase = SHOP_WORDS.sub("store", phrase)
    if store_phrase != phrase:                      # NAICS terms say "stores"; people say "shop"
        queries.append((store_phrase, 80))
    expansions = naics_style_phrases(phrase) if len(phrase.split()) <= 5 else []  # only for business descriptions
    queries += [(alt, 40) for alt in expansions]

    rows = []
    for text, limit in queries:
        rows += _search(text, limit, cur)

    best, seen = {}, set()
    for r in rows:  # vote by code: best similarity, small bonus for several matching index terms
        b = best.setdefault(r["naics_code"], {"naics_code": r["naics_code"], "sim": -1.0,
                                              "hits": 0, "matched_on": None})
        key = (r["naics_code"], r["description"])
        if key not in seen:                         # the same term can come back from several searches
            seen.add(key)
            b["hits"] += 1
        if float(r["sim"]) > b["sim"]:
            b["sim"], b["matched_on"] = float(r["sim"]), r["description"]

    ranked = sorted(best.values(),
                    key=lambda b: b["sim"] + 0.01 * (b["hits"] - 1) + _sector_bonus(b["naics_code"], business_text),
                    reverse=True)[:top_k]
    if not ranked:
        return {"naics_code": None, "naics_title": None, "confidence": 0.0,
                "business_phrase": phrase, "expansions": expansions, "candidates": []}

    codes = {f"c{i}": b["naics_code"] for i, b in enumerate(ranked)}
    titles = {r["naics_code"]: r["naics_title"] for r in db.query(
        "SELECT naics_code, naics_title FROM REGRADAR_DB.GOLD.DIM_INDUSTRY WHERE naics_code IN ("
        + ", ".join(f"%({k})s" for k in codes) + ")", codes, cur)}
    candidates = [{"naics_code": b["naics_code"], "naics_title": titles.get(b["naics_code"]),
                   "confidence": round(b["sim"], 3), "matched_on": b["matched_on"]} for b in ranked]
    return {**candidates[0], "business_phrase": phrase, "expansions": expansions, "candidates": candidates}


if __name__ == "__main__":
    text = " ".join(sys.argv[1:]) or "I want to open a cafe in Fenway"
    p = profile(text)
    print(f"business phrase: {p['business_phrase']!r}   expansions: {p['expansions']}")
    for c in p["candidates"]:
        print(f"  {c['naics_code']}  {(c['naics_title'] or ''):<55}  conf {c['confidence']:.3f}  "
              f"(matched: {c['matched_on']})")
