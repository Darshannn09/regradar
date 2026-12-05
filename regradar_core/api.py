"""RegRadar service layer: the functions every screen, the agent and the MCP server call.

How this file is organised: the team contract (Day 1) defined each function with fake data;
real versions were added further down as each data source came online. Python uses the LAST
definition of a name, so the live version of each function is the one lowest in the file.
The earlier versions are kept as _fake_* / *_v1 / *_v2 for testing and as a record of the build.

Live functions and their data
    profile(text)            business text -> NAICS code + top-3 candidates  (AI.NAICS_INDEX_EMB, Pranjal)
    match(naics, text)       federal + MA rules, hybrid search + MA agency    (AI.RULE_CHUNKS, SILVER.MA_REGULATIONS)
    ask(question, profile)   LangGraph agent: route, SQL, answer, sources     (agents/graph.py, Pranjal)
    rules(naics, days)       upcoming deadlines: industry tags + search + sector keywords  (GOLD.FACT_RULE)
    location(industry, hoods) residents, students, transit, food businesses   (GOLD.FACT_NEIGHBORHOOD_PROFILE)
    neighborhoods()          the 26 Boston neighborhoods                       (GOLD.DIM_NEIGHBORHOOD)
    cfr_parts(naics), diff(citation)  eCFR change history per regulation      (GOLD.FACT_CFR_CHANGE)
    pipeline_status()        latest Airflow run                                (APP.PIPELINE_RUNS)
    brief(profile, hood)     one-page compliance brief built from the above
"""
import os
import time

FAKE = os.getenv("REGRADAR_FAKE", "1") == "1"


# --------------------------------------------------------------------------- profile
def profile(business_text: str) -> dict:
    """Business description -> industry code. Owner: Pranjal."""
    return {"naics_code": "722515", "naics_title": "Snack and Nonalcoholic Beverage Bars",
            "confidence": 0.91, "business_text": business_text}


# --------------------------------------------------------------------------- match
def match(naics_code: str, text: str | None = None, limit: int = 20) -> list[dict]:
    """Industry (and optional text) -> relevant rules, ranked. Owner: Pranjal."""
    rows = [
        {"rule_key": 1, "title": "Food safety: preventive controls for human food", "citation": "21 CFR 117",
         "level": "Federal", "agency": "Food and Drug Administration", "score": 0.89,
         "url": "https://www.ecfr.gov/current/title-21/part-117"},
        {"rule_key": 2, "title": "Food labeling", "citation": "21 CFR 101", "level": "Federal",
         "agency": "Food and Drug Administration", "score": 0.84, "url": "https://www.ecfr.gov/current/title-21/part-101"},
        {"rule_key": 3, "title": "State sanitary code: food establishments", "citation": "105 CMR 590", "level": "MA",
         "agency": "Massachusetts Department of Public Health", "score": 0.82,
         "url": "https://www.mass.gov/regulations/105-CMR-590"},
        {"rule_key": 4, "title": "Minimum wage", "citation": "454 CMR 27", "level": "MA",
         "agency": "Massachusetts Department of Labor Standards", "score": 0.71,
         "url": "https://www.mass.gov/regulations/454-CMR-27"},
        {"rule_key": 5, "title": "Earned sick time", "citation": "940 CMR 33", "level": "MA",
         "agency": "Massachusetts Attorney General", "score": 0.68,
         "url": "https://www.mass.gov/regulations/940-CMR-3300-earned-sick-time"},
        {"rule_key": 6, "title": "Occupational safety: general industry standards", "citation": "29 CFR 1910",
         "level": "Federal", "agency": "Occupational Safety and Health Administration", "score": 0.61,
         "url": "https://www.ecfr.gov/current/title-29/part-1910"},
    ]
    return rows[:limit]


# --------------------------------------------------------------------------- rules
def rules(naics_code: str, days: int = 60) -> list[dict]:
    """Upcoming comment deadlines and effective dates for the industry. Owner: Shreya (SQL on FACT_RULE)."""
    return [
        {"title": "Example proposed rule on food labeling", "deadline_type": "Comment deadline",
         "date": "2026-12-15", "agency": "Food and Drug Administration", "url": "https://www.federalregister.gov/"},
        {"title": "Example final rule on workplace safety", "deadline_type": "Takes effect",
         "date": "2027-01-01", "agency": "Occupational Safety and Health Administration", "url": "https://www.federalregister.gov/"},
    ]


# --------------------------------------------------------------------------- diff
def diff(cfr_citation_or_bill_id: str) -> dict:
    """Version history of a CFR part or bill. Owner: Shreya (SQL) + Pranjal (bill summaries)."""
    return {"id": cfr_citation_or_bill_id,
            "changes_by_year": [{"year": y, "changes": c, "substantive": s}
                                for y, c, s in [(2021, 12, 4), (2022, 18, 7), (2023, 9, 3), (2024, 15, 6), (2025, 11, 5)]],
            "summary": "Example: most changes were editorial; substantive changes cluster in 2022 and 2024."}


# --------------------------------------------------------------------------- comments
def comments(document_id: str) -> dict:
    """Public comment themes for one rule document. Owner: Shreya (SQL) + Pranjal (themes)."""
    return {"document_id": document_id, "deadline": "2026-12-15",
            "themes": [{"label": "Compliance cost for small businesses", "count": 42, "example": "Example comment text."},
                       {"label": "Request for longer phase-in period", "count": 27, "example": "Example comment text."}]}


# --------------------------------------------------------------------------- location
def location(industry: str, neighborhoods: list[str]) -> list[dict]:
    """Compare neighborhoods for a business. Owner: Shreya (SQL on the location star)."""
    data = {"Fenway": {"residents": 33093, "students": 85537, "stations": 8, "competitors": 279},
            "Jamaica Plain": {"residents": 44235, "students": 0, "stations": 5, "competitors": 98}}
    out = []
    for n in neighborhoods:
        d = data.get(n, {"residents": 0, "students": 0, "stations": 0, "competitors": 0})
        people = d["residents"] + d["students"]
        out.append({"neighborhood": n, **d,
                    "people_per_competitor": round(people / d["competitors"]) if d["competitors"] else None})
    return out


# --------------------------------------------------------------------------- ask
def ask(question: str, user_profile: dict | None = None) -> dict:
    """Plain-English question -> answer with route, SQL, rows and sources. Owner: Pranjal (LangGraph agent)."""
    start = time.time()
    return {"answer": "Fenway has 279 licensed food businesses; Jamaica Plain has 98.",
            "route": "text-to-SQL",
            "sql": ("SELECT n.neighborhood_name, COUNT(*) AS food_businesses\n"
                    "FROM REGRADAR_DB.GOLD.FACT_ESTABLISHMENT e\n"
                    "JOIN REGRADAR_DB.GOLD.DIM_NEIGHBORHOOD n ON n.neighborhood_key = e.neighborhood_key\n"
                    "WHERE n.neighborhood_name IN ('Fenway', 'Jamaica Plain')\n"
                    "GROUP BY n.neighborhood_name"),
            "rows": [{"neighborhood_name": "Fenway", "food_businesses": 279},
                     {"neighborhood_name": "Jamaica Plain", "food_businesses": 98}],
            "sources": ["Analyze Boston food licenses"], "confident": True,
            "latency_s": round(time.time() - start, 2)}


# --------------------------------------------------------------------------- brief
def brief(user_profile: dict, neighborhood: str) -> dict:
    """One-page compliance brief, assembled from the functions above. Owner: Shreya."""
    naics = user_profile.get("naics_code", "722515")
    return {"summary": f"Key rules, deadlines and location facts for a {user_profile.get('business_text', 'business')} in {neighborhood}.",
            "obligations": match(naics, limit=6), "deadlines": rules(naics),
            "location": location(user_profile.get("business_text", ""), [neighborhood, "Jamaica Plain"])}


# ---------------------------------------------------------------------------
# Real AI layer (Pranjal's code in regradar_core/ai and agents/).
# These replace the fake versions above; the fakes stay available as
# _fake_profile, _fake_match and _fake_ask.
# ---------------------------------------------------------------------------
_fake_profile, _fake_match, _fake_ask = profile, match, ask


def profile(business_text: str) -> dict:
    """Business text -> NAICS code, using embedding similarity."""
    from regradar_core.ai.profile import profile as ai_profile
    p = ai_profile(business_text)
    return {**p, "business_text": business_text}


def match(naics_code: str, text: str | None = None, limit: int = 20) -> list[dict]:
    """Federal + Massachusetts rules, the same two searches as the agent's rule retriever."""
    from regradar_core.ai.search import industry_title, match as ai_match
    title = industry_title(naics_code) if naics_code else None
    query = f"rules for {title} businesses: {text or ''}" if title else (text or "small business rules")
    federal = [r for r in ai_match(naics_code=naics_code, text=query, limit=limit,
                                   weights=(0.50, 0.15, 0.35) if naics_code else None)
               if r.get("source_system") != "mass.gov"]
    ma = [r for r in ai_match(text=query, limit=5, weights=(1.0, 0.0, 0.0), source="mass.gov")
          if (r.get("vec_score") or 0) >= 0.20]
    out = []
    for r in federal[:max(limit - len(ma), 0)] + ma:
        is_ma = r.get("source_system") == "mass.gov"
        out.append({**r,
                    "rule_key": r.get("rule_key") or r.get("document_number"),
                    "citation": r.get("document_number"),
                    "level": "MA" if is_ma else "Federal",
                    "agency": r.get("agency") or r.get("jurisdiction")})
    return sorted(out, key=lambda r: r.get("score") or 0, reverse=True)


def ask(question: str, user_profile: dict | None = None, user_name: str = "app") -> dict:
    """The LangGraph agent, reshaped for the Ask RegRadar screen."""
    try:
        from agents.graph import ask as ai_ask
        r = ai_ask(question, profile=user_profile, user_name=user_name)
    except Exception as e:  # show the problem in the chat instead of crashing the app
        return {"answer": f"The AI layer couldn't answer: {e}", "route": "error", "sql": None,
                "rows": [], "sources": [], "source_details": [], "confident": False,
                "latency_s": 0.0, "steps": []}
    details = r.get("sources") or []
    r["source_details"] = details
    r["sources"] = [" ".join(str(x) for x in (s.get("document_number"), s.get("title")) if x)
                    if isinstance(s, dict) else str(s) for s in details]
    if r.get("records"):
        r["rows"] = r["records"]
    return r



# ---------------------------------------------------------------------------
# Real location data (gold tables)
# ---------------------------------------------------------------------------
_fake_location = location
_NEIGHBORHOODS = None


def neighborhoods() -> list[str]:
    """Every Boston neighborhood in the warehouse, for dropdowns."""
    global _NEIGHBORHOODS
    if _NEIGHBORHOODS is None:
        from regradar_core.ai.db import query
        rows = query("SELECT neighborhood_name FROM REGRADAR_DB.GOLD.DIM_NEIGHBORHOOD "
                     "WHERE neighborhood_key <> -1 ORDER BY neighborhood_name")
        _NEIGHBORHOODS = [r["neighborhood_name"] for r in rows]
    return _NEIGHBORHOODS


def location(industry: str, neighborhoods: list[str]) -> list[dict]:
    """Residents, students, transit and food-business competition per neighborhood (latest snapshot)."""
    from regradar_core.ai.db import query
    if not neighborhoods:
        return []
    params = {f"h{i}": h for i, h in enumerate(neighborhoods)}
    rows = query(f"""
        WITH latest AS (
            SELECT * FROM REGRADAR_DB.GOLD.FACT_NEIGHBORHOOD_PROFILE
            QUALIFY ROW_NUMBER() OVER (PARTITION BY neighborhood_key ORDER BY snapshot_date_key DESC) = 1)
        SELECT n.neighborhood_name AS neighborhood,
               COALESCE(p.residents, 0) AS residents,
               COALESCE(p.students_nearby, 0) AS students,
               COALESCE(p.transit_station_count, 0) AS stations,
               COALESCE(p.food_establishment_count, 0) AS competitors,
               p.median_household_income AS median_income
        FROM REGRADAR_DB.GOLD.DIM_NEIGHBORHOOD n
        LEFT JOIN latest p ON p.neighborhood_key = n.neighborhood_key
        WHERE n.neighborhood_name IN ({", ".join(f"%({k})s" for k in params)})""", params)
    by_name = {r["neighborhood"]: r for r in rows}
    out = []
    for h in neighborhoods:  # keep the order the user picked
        r = by_name.get(h)
        if not r:
            continue
        res, comp = int(r["residents"] or 0), int(r["competitors"] or 0)
        out.append({"neighborhood": h, "residents": res, "students": int(r["students"] or 0),
                    "stations": int(r["stations"] or 0), "competitors": comp,
                    "people_per_competitor": round(res / comp) if comp else None,
                    "median_income": r["median_income"]})
    return out


# ------------------------------------------------------------------ Real deadlines
_fake_rules = rules

_DEADLINES_SQL = """
WITH d AS (
  SELECT f.rule_key, r.title, r.html_url AS url, a.agency_name AS agency,
         'Comment deadline' AS deadline_type, dd.full_date AS date
  FROM REGRADAR_DB.GOLD.FACT_RULE f
  JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.rule_key = f.rule_key
  LEFT JOIN REGRADAR_DB.GOLD.DIM_AGENCY a ON a.agency_key = f.primary_agency_key
  JOIN REGRADAR_DB.GOLD.DIM_DATE dd ON dd.date_key = f.comment_end_date_key
  UNION ALL
  SELECT f.rule_key, r.title, r.html_url, a.agency_name, 'Takes effect', dd.full_date
  FROM REGRADAR_DB.GOLD.FACT_RULE f
  JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.rule_key = f.rule_key
  LEFT JOIN REGRADAR_DB.GOLD.DIM_AGENCY a ON a.agency_key = f.primary_agency_key
  JOIN REGRADAR_DB.GOLD.DIM_DATE dd ON dd.date_key = f.effective_date_key)
SELECT DISTINCT title, deadline_type, date, agency, url FROM d
WHERE date BETWEEN CURRENT_DATE AND DATEADD(day, %(days)s, CURRENT_DATE) {extra}
ORDER BY date LIMIT 50"""

_SECTOR_FILTER = """AND rule_key IN (SELECT bi.rule_key
  FROM REGRADAR_DB.GOLD.BRIDGE_RULE_INDUSTRY bi
  JOIN REGRADAR_DB.GOLD.DIM_INDUSTRY i ON i.industry_key = bi.industry_key
  WHERE LEFT(i.naics_code, 3) = LEFT(%(naics)s, 3))"""


def rules(naics_code: str, days: int = 60) -> list[dict]:
    """Upcoming comment deadlines and effective dates, for the business's sector if any."""
    from regradar_core.ai.db import query
    params = {"days": int(days), "naics": str(naics_code or "")}
    rows = query(_DEADLINES_SQL.format(extra=_SECTOR_FILTER), params) if naics_code else []
    if not rows:
        rows = query(_DEADLINES_SQL.format(extra=""), params)
    return [{"title": r["title"], "deadline_type": r["deadline_type"], "date": str(r["date"]),
             "agency": r["agency"] or "", "url": r["url"] or ""} for r in rows]


# ------------------------------------------------------------------ Relevant deadlines (v2)
_RELEVANT_SQL = """
WITH tagged AS (
  SELECT bi.rule_key FROM REGRADAR_DB.GOLD.BRIDGE_RULE_INDUSTRY bi
  JOIN REGRADAR_DB.GOLD.DIM_INDUSTRY i ON i.industry_key = bi.industry_key
  WHERE i.naics_code IN (LEFT(%(naics)s, 3), LEFT(%(naics)s, 2))
     OR (i.naics_code = '44-45' AND LEFT(%(naics)s, 2) IN ('44', '45'))),
d AS (
  SELECT f.rule_key, r.document_number, r.title, r.html_url AS url, a.agency_name AS agency,
         'Comment deadline' AS deadline_type, dd.full_date AS date
  FROM REGRADAR_DB.GOLD.FACT_RULE f
  JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.rule_key = f.rule_key
  LEFT JOIN REGRADAR_DB.GOLD.DIM_AGENCY a ON a.agency_key = f.primary_agency_key
  JOIN REGRADAR_DB.GOLD.DIM_DATE dd ON dd.date_key = f.comment_end_date_key
  UNION ALL
  SELECT f.rule_key, r.document_number, r.title, r.html_url, a.agency_name, 'Takes effect', dd.full_date
  FROM REGRADAR_DB.GOLD.FACT_RULE f
  JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.rule_key = f.rule_key
  LEFT JOIN REGRADAR_DB.GOLD.DIM_AGENCY a ON a.agency_key = f.primary_agency_key
  JOIN REGRADAR_DB.GOLD.DIM_DATE dd ON dd.date_key = f.effective_date_key)
SELECT DISTINCT title, deadline_type, date, agency, url,
       IFF(rule_key IN (SELECT rule_key FROM tagged), 'Industry tag', 'Matched your business') AS why
FROM d
WHERE date BETWEEN CURRENT_DATE AND DATEADD(day, %(days)s, CURRENT_DATE)
  AND (rule_key IN (SELECT rule_key FROM tagged) {docs})
ORDER BY date LIMIT 50"""

_RULES_CACHE = {}


def rules(naics_code: str, days: int = 60) -> list[dict]:
    """Upcoming deadlines that matter to this business: industry-tagged rules + rules search ranks as relevant."""
    from regradar_core.ai.db import query
    key = (naics_code, int(days))
    if key in _RULES_CACHE:
        return _RULES_CACHE[key]
    docs = [m["document_number"] for m in match(naics_code, None, 100) if m.get("document_number")]
    params = {"days": int(days), "naics": str(naics_code or "")}
    params.update({f"d{i}": d for i, d in enumerate(docs)})
    doc_filter = ("OR document_number IN (" + ", ".join(f"%(d{i})s" for i in range(len(docs))) + ")") if docs else ""
    rows = query(_RELEVANT_SQL.format(docs=doc_filter), params)
    out = [{"title": r["title"], "deadline_type": r["deadline_type"], "date": str(r["date"]),
            "agency": r["agency"] or "", "url": r["url"] or "", "why": r["why"]} for r in rows]
    _RULES_CACHE[key] = out
    return out


# ------------------------------------------------------------------ Relevant deadlines (v3: tags + search + topic keywords)
_FOOD_WORDS = ["food", "sodium", "salt", "additive", "labeling", "nutrition", "menu", "restaurant", "sanitation"]
_RETAIL_WORDS = ["retail", "consumer", "product safety"]
_EMPLOYER_WORDS = ["minimum wage", "overtime", "workplace safety", "small business"]


def _topic_words(naics_code: str) -> list[str]:
    c = str(naics_code or "")
    words = list(_EMPLOYER_WORDS)
    if c[:3] in ("311", "312", "445", "722"):
        words += _FOOD_WORDS
    if c[:2] in ("44", "45"):
        words += _RETAIL_WORDS
    return words


_V3_SQL = """
WITH tagged AS (
  SELECT bi.rule_key FROM REGRADAR_DB.GOLD.BRIDGE_RULE_INDUSTRY bi
  JOIN REGRADAR_DB.GOLD.DIM_INDUSTRY i ON i.industry_key = bi.industry_key
  WHERE i.naics_code IN (LEFT(%(naics)s, 3), LEFT(%(naics)s, 2))
     OR (i.naics_code = '44-45' AND LEFT(%(naics)s, 2) IN ('44', '45'))),
d AS (
  SELECT f.rule_key, r.document_number, r.title, r.html_url AS url, a.agency_name AS agency,
         'Comment deadline' AS deadline_type, dd.full_date AS date
  FROM REGRADAR_DB.GOLD.FACT_RULE f
  JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.rule_key = f.rule_key
  LEFT JOIN REGRADAR_DB.GOLD.DIM_AGENCY a ON a.agency_key = f.primary_agency_key
  JOIN REGRADAR_DB.GOLD.DIM_DATE dd ON dd.date_key = f.comment_end_date_key
  UNION ALL
  SELECT f.rule_key, r.document_number, r.title, r.html_url, a.agency_name, 'Takes effect', dd.full_date
  FROM REGRADAR_DB.GOLD.FACT_RULE f
  JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.rule_key = f.rule_key
  LEFT JOIN REGRADAR_DB.GOLD.DIM_AGENCY a ON a.agency_key = f.primary_agency_key
  JOIN REGRADAR_DB.GOLD.DIM_DATE dd ON dd.date_key = f.effective_date_key)
SELECT DISTINCT document_number, title, deadline_type, date, agency, url,
       rule_key IN (SELECT rule_key FROM tagged) AS is_tagged
FROM d
WHERE date BETWEEN CURRENT_DATE AND DATEADD(day, %(days)s, CURRENT_DATE)
  AND (rule_key IN (SELECT rule_key FROM tagged) {docs} {words})
ORDER BY date LIMIT 50"""

_RULES_CACHE = {}


def rules(naics_code: str, days: int = 60) -> list[dict]:
    """Upcoming deadlines for this business: industry tags + search matches + sector topic keywords."""
    from regradar_core.ai.db import query
    key = (naics_code, int(days))
    if key in _RULES_CACHE:
        return _RULES_CACHE[key]
    docs = [m["document_number"] for m in match(naics_code, None, 100) if m.get("document_number")]
    words = _topic_words(naics_code)
    params = {"days": int(days), "naics": str(naics_code or "")}
    params.update({f"d{i}": d for i, d in enumerate(docs)})
    params.update({f"w{i}": f"%{w}%" for i, w in enumerate(words)})
    doc_sql = ("OR document_number IN (" + ", ".join(f"%(d{i})s" for i in range(len(docs))) + ")") if docs else ""
    word_sql = "OR title ILIKE ANY (" + ", ".join(f"%(w{i})s" for i in range(len(words))) + ")"
    rows = query(_V3_SQL.format(docs=doc_sql, words=word_sql), params)
    doc_set = set(docs)
    out = []
    for r in rows:
        why = ("Industry tag" if r["is_tagged"] else
               "Search match" if r["document_number"] in doc_set else "Topic keyword")
        out.append({"title": r["title"], "deadline_type": r["deadline_type"], "date": str(r["date"]),
                    "agency": r["agency"] or "", "url": r["url"] or "", "why": why})
    _RULES_CACHE[key] = out
    return out


# ------------------------------------------------------------------ Real rule-diff timeline (eCFR history)
_fake_diff = diff
_N = "COALESCE(c.change_count, 1)"


def cfr_parts(naics_code: str | None = None, limit: int = 15) -> list[dict]:
    """Regulations with tracked change history: those linked to this business's rules first."""
    from regradar_core.ai.db import query
    base = f"""SELECT p.cfr_citation AS citation, ANY_VALUE(p.part_name) AS part_name, SUM({_N}) AS changes
               FROM REGRADAR_DB.GOLD.FACT_CFR_CHANGE c
               JOIN REGRADAR_DB.GOLD.DIM_CFR_PART p ON p.cfr_part_key = c.cfr_part_key
               {{where}} GROUP BY 1 ORDER BY changes DESC LIMIT {int(limit)}"""
    rows = []
    if naics_code:
        docs = [m["document_number"] for m in match(naics_code, None, 100) if m.get("document_number")]
        if docs:
            params = {f"d{i}": d for i, d in enumerate(docs)}
            where = ("WHERE p.cfr_citation IN (SELECT p2.cfr_citation "
                     "FROM REGRADAR_DB.GOLD.BRIDGE_RULE_CFR_PART b "
                     "JOIN REGRADAR_DB.GOLD.DIM_CFR_PART p2 ON p2.cfr_part_key = b.cfr_part_key "
                     "JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.rule_key = b.rule_key "
                     "WHERE r.document_number IN (" + ", ".join(f"%({k})s" for k in params) + "))")
            try:
                rows = query(base.format(where=where), params)
            except Exception as e:  # noqa: BLE001  fall back to the most-changed parts
                print(f"(cfr_parts: linked lookup skipped: {e})")
    relevant = bool(rows)
    if not rows:
        rows = query(base.format(where=""))
    return [{"citation": r["citation"], "part_name": r["part_name"] or "", "changes": int(r["changes"] or 0),
             "relevant": relevant} for r in rows]


def diff(cfr_citation_or_bill_id: str) -> dict:
    """Yearly change history for one CFR part, its most recent changes, and a one-line summary."""
    from regradar_core.ai.db import query
    p = {"c": cfr_citation_or_bill_id}
    join = """FROM REGRADAR_DB.GOLD.FACT_CFR_CHANGE c
              JOIN REGRADAR_DB.GOLD.DIM_CFR_PART p ON p.cfr_part_key = c.cfr_part_key
              JOIN REGRADAR_DB.GOLD.DIM_DATE d ON d.date_key = c.change_date_key
              WHERE p.cfr_citation = %(c)s AND c.change_date_key <> -1"""
    years = query(f"""SELECT YEAR(d.full_date) AS year, SUM({_N}) AS changes,
                      SUM(IFF(c.is_substantive, {_N}, 0)) AS substantive,
                      SUM(IFF(c.is_removed, {_N}, 0)) AS removed
                      {join} GROUP BY 1 ORDER BY 1""", p)
    recent = query(f"""SELECT d.full_date AS date, c.section_identifier AS section,
                       c.is_substantive AS substantive, c.is_removed AS removed
                       {join} ORDER BY d.full_date DESC LIMIT 15""", p)
    name = query("SELECT ANY_VALUE(part_name) AS n FROM REGRADAR_DB.GOLD.DIM_CFR_PART WHERE cfr_citation = %(c)s", p)
    timeline = [{"year": str(r["year"]), "changes": int(r["changes"] or 0),
                 "substantive": int(r["substantive"] or 0), "removed": int(r["removed"] or 0)} for r in years]
    total = sum(t["changes"] for t in timeline)
    subst = sum(t["substantive"] for t in timeline)
    if total:
        busiest = max(timeline, key=lambda t: t["changes"])["year"]
        summary = (f"{total} changes since {timeline[0]['year']}, of which {subst} were substantive "
                   f"({round(100 * subst / total)}%). Busiest year: {busiest}.")
    else:
        summary = "No recorded changes for this regulation."
    return {"citation": cfr_citation_or_bill_id, "part_name": (name[0]["n"] if name else "") or "",
            "timeline": timeline, "recent": [{**r, "date": str(r["date"])} for r in recent],
            "summary": summary}


# ------------------------------------------------------------------ Rule-diff v2: order by relevance, first year = baseline
def cfr_parts(naics_code: str | None = None, limit: int = 15) -> list[dict]:
    """Tracked regulations, most linked to this business's rules first."""
    from regradar_core.ai.db import query
    docs = ([m["document_number"] for m in match(naics_code, None, 100) if m.get("document_number")]
            if naics_code else [])
    rows = []
    if docs:
        params = {f"d{i}": d for i, d in enumerate(docs)}
        try:
            rows = query(f"""
                WITH links AS (
                  SELECT p2.cfr_citation, COUNT(DISTINCT b.rule_key) AS linked
                  FROM REGRADAR_DB.GOLD.BRIDGE_RULE_CFR_PART b
                  JOIN REGRADAR_DB.GOLD.DIM_CFR_PART p2 ON p2.cfr_part_key = b.cfr_part_key
                  JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.rule_key = b.rule_key
                  WHERE r.document_number IN ({", ".join(f"%({k})s" for k in params)})
                  GROUP BY 1)
                SELECT p.cfr_citation AS citation, ANY_VALUE(p.part_name) AS part_name,
                       SUM({_N}) AS changes, ANY_VALUE(l.linked) AS linked
                FROM REGRADAR_DB.GOLD.FACT_CFR_CHANGE c
                JOIN REGRADAR_DB.GOLD.DIM_CFR_PART p ON p.cfr_part_key = c.cfr_part_key
                JOIN links l ON l.cfr_citation = p.cfr_citation
                GROUP BY 1 ORDER BY linked DESC, changes DESC LIMIT {int(limit)}""", params)
        except Exception as e:  # noqa: BLE001
            print(f"(cfr_parts: linked lookup skipped: {e})")
    relevant = bool(rows)
    if not rows:
        rows = query(f"""SELECT p.cfr_citation AS citation, ANY_VALUE(p.part_name) AS part_name,
                            SUM({_N}) AS changes, 0 AS linked
                         FROM REGRADAR_DB.GOLD.FACT_CFR_CHANGE c
                         JOIN REGRADAR_DB.GOLD.DIM_CFR_PART p ON p.cfr_part_key = c.cfr_part_key
                         GROUP BY 1 ORDER BY changes DESC LIMIT {int(limit)}""")
    return [{"citation": r["citation"], "part_name": r["part_name"] or "", "changes": int(r["changes"] or 0),
             "linked_rules": int(r["linked"] or 0), "relevant": relevant} for r in rows]


_diff_v1 = diff


def diff(cfr_citation_or_bill_id: str) -> dict:
    """Same as before, but the first tracked year is treated as the baseline snapshot."""
    d = _diff_v1(cfr_citation_or_bill_id)
    t = d["timeline"]
    if len(t) > 1:
        later = t[1:]
        total = sum(x["changes"] for x in later)
        subst = sum(x["substantive"] for x in later)
        busiest = max(later, key=lambda x: x["changes"])["year"]
        d["summary"] = (f"Tracked since {t[0]['year']} (first version, used as the baseline). "
                        f"Since then: {total} changes, {subst} substantive"
                        + (f" ({round(100 * subst / total)}%)" if total else "")
                        + f". Busiest year: {busiest}.")
    return d


# ------------------------------------------------------------------ Pipeline status (Airflow run log)
def pipeline_status() -> dict | None:
    """Latest Airflow run from APP.PIPELINE_RUNS, plus the last successful one."""
    from datetime import datetime, timezone
    from regradar_core.ai.db import query
    sql = ("SELECT run_id, dag_id, started_at, finished_at, status FROM REGRADAR_DB.APP.PIPELINE_RUNS "
           "{where} ORDER BY finished_at DESC NULLS LAST LIMIT 1")
    last = query(sql.format(where=""))
    if not last:
        return None
    ok = query(sql.format(where="WHERE status = 'success'"))

    def info(r):
        fin, sta = r["finished_at"], r["started_at"]
        now = datetime.now(timezone.utc)
        ago_h = (now - fin).total_seconds() / 3600 if fin else None
        ago = (f"{int(ago_h * 60)} min ago" if ago_h is not None and ago_h < 1 else
               f"{ago_h:.0f} h ago" if ago_h is not None and ago_h < 48 else
               f"{ago_h / 24:.0f} days ago" if ago_h is not None else "unknown")
        secs = (fin - sta).total_seconds() if fin and sta else None
        took = f"{int(secs // 60)} min {int(secs % 60)} s" if secs is not None else "unknown"
        return {"status": r["status"], "finished": fin.strftime("%b %d, %H:%M UTC") if fin else "",
                "ago": ago, "took": took, "run_id": r["run_id"], "dag_id": r["dag_id"]}

    return {"last": info(last[0]), "last_success": info(ok[0]) if ok else None}


# ------------------------------------------------------------------ MA rules: agency + link from SILVER.MA_REGULATIONS
import re as _re
from urllib.parse import quote as _quote

_MA_INFO = None
_MA_FALLBACK = {"105 CMR 590": "Department of Public Health",
                "454 CMR 27": "Department of Labor Standards",
                "940 CMR 33": "Office of the Attorney General"}


def _ma_info() -> dict:
    """Citation -> agency, read from the header of each regulation's full text."""
    global _MA_INFO
    if _MA_INFO is None:
        from regradar_core.ai.db import query
        _MA_INFO = {}
        try:
            for r in query("SELECT citation, LEFT(full_text, 300) AS head FROM REGRADAR_DB.SILVER.MA_REGULATIONS"):
                m = _re.search(r"CMR:\s*(.+?)(?:\s{2,}|\d)", r["head"] or "")
                if m:
                    words = m.group(1).strip().title().split()
                    small = {"Of", "The", "And", "For"}
                    _MA_INFO[r["citation"]] = " ".join(w.lower() if i and w in small else w
                                                       for i, w in enumerate(words))
        except Exception as e:  # noqa: BLE001
            print(f"(MA agency lookup skipped: {e})")
    return _MA_INFO


_match_v2 = match


def match(naics_code: str, text: str | None = None, limit: int = 20) -> list[dict]:
    """Same search, with Massachusetts agency names and a mass.gov link filled in."""
    rows = _match_v2(naics_code, text, limit)
    info = _ma_info()
    for r in rows:
        if r.get("level") == "MA":
            cit = r.get("citation") or ""
            r["agency"] = info.get(cit) or _MA_FALLBACK.get(cit) or r.get("agency")
            if not r.get("url"):
                r["url"] = "https://www.mass.gov/search?q=" + _quote(cit)
    return rows


# ------------------------------------------------------------------ Saved profiles + saved rules (APP schema)
def save_profile(user_name: str, profile: dict, neighborhood: str) -> None:
    from regradar_core.ai.db import query
    query("INSERT INTO REGRADAR_DB.APP.USER_PROFILES (USER_NAME, BUSINESS_TEXT, NAICS_CODE, NEIGHBORHOOD, CREATED_AT) "
          "VALUES (%(u)s, %(b)s, %(n)s, %(h)s, CURRENT_TIMESTAMP())",
          {"u": user_name, "b": profile.get("business_text"), "n": profile.get("naics_code"), "h": neighborhood})


def latest_profile(user_name: str) -> dict | None:
    from regradar_core.ai.db import query
    rows = query("SELECT business_text, naics_code, neighborhood FROM REGRADAR_DB.APP.USER_PROFILES "
                 "WHERE user_name = %(u)s ORDER BY created_at DESC LIMIT 1", {"u": user_name})
    return rows[0] if rows else None


def save_rule(user_name: str, rule_key: str) -> None:
    from regradar_core.ai.db import query
    query("""MERGE INTO REGRADAR_DB.APP.SAVED_RULES t
             USING (SELECT %(u)s AS user_name, %(k)s AS rule_key) s
             ON t.user_name = s.user_name AND t.rule_key = s.rule_key
             WHEN NOT MATCHED THEN INSERT (user_name, rule_key, saved_at)
                                   VALUES (s.user_name, s.rule_key, CURRENT_TIMESTAMP())""",
          {"u": user_name, "k": rule_key})


def unsave_rule(user_name: str, rule_key: str) -> None:
    from regradar_core.ai.db import query
    query("DELETE FROM REGRADAR_DB.APP.SAVED_RULES WHERE user_name = %(u)s AND rule_key = %(k)s",
          {"u": user_name, "k": rule_key})


def saved_rules(user_name: str) -> list[dict]:
    from regradar_core.ai.db import query
    rows = query("""SELECT s.rule_key AS citation, ANY_VALUE(r.title) AS title, ANY_VALUE(r.html_url) AS url,
                           MAX(s.saved_at) AS saved_at
                    FROM REGRADAR_DB.APP.SAVED_RULES s
                    LEFT JOIN REGRADAR_DB.GOLD.DIM_RULE r ON r.document_number = s.rule_key
                    WHERE s.user_name = %(u)s GROUP BY 1 ORDER BY saved_at DESC""", {"u": user_name})
    out = []
    for r in rows:
        url = r["url"] or ("https://www.mass.gov/search?q=" + _quote(r["citation"]) if "CMR" in (r["citation"] or "") else "")
        out.append({"citation": r["citation"], "title": r["title"] or "", "url": url, "saved_at": str(r["saved_at"])[:16]})
    return out


# ------------------------------------------------------------------ Speed: cache read-only lookups
import functools as _ft

_profile_live, _match_live, _location_live = profile, match, location
_cfr_parts_live, _diff_live = cfr_parts, diff


@_ft.lru_cache(maxsize=256)
def _profile_c(text): return _profile_live(text)
@_ft.lru_cache(maxsize=256)
def _match_c(naics, text, limit): return _match_live(naics, text, limit)
@_ft.lru_cache(maxsize=256)
def _location_c(industry, hoods): return _location_live(industry, list(hoods))
@_ft.lru_cache(maxsize=128)
def _cfr_parts_c(naics, limit): return _cfr_parts_live(naics, limit)
@_ft.lru_cache(maxsize=128)
def _diff_c(citation): return _diff_live(citation)


def profile(business_text: str) -> dict:
    return dict(_profile_c(business_text))
def match(naics_code: str, text: str | None = None, limit: int = 20) -> list[dict]:
    return [dict(r) for r in _match_c(naics_code, text, limit)]
def location(industry: str, neighborhoods: list[str]) -> list[dict]:
    return [dict(r) for r in _location_c(industry, tuple(neighborhoods or []))]
def cfr_parts(naics_code: str | None = None, limit: int = 15) -> list[dict]:
    return [dict(r) for r in _cfr_parts_c(naics_code, limit)]
def diff(cfr_citation_or_bill_id: str) -> dict:
    return dict(_diff_c(cfr_citation_or_bill_id))


# ------------------------------------------------------------------ ZIP codes in questions -> neighborhood (DIM_ZIP)
import re as _re_zip

_ZIP_CACHE = {}


def zip_to_neighborhood(text: str) -> tuple[str, str] | None:
    """First Boston ZIP code in the text and its neighborhood, e.g. ('02119', 'Roxbury')."""
    m = _re_zip.search(r"\b(02\d{3})\b", text or "")
    if not m:
        return None
    z = m.group(1)
    if z not in _ZIP_CACHE:
        from regradar_core.ai.db import query
        rows = query("SELECT primary_neighborhood_name AS n FROM REGRADAR_DB.GOLD.DIM_ZIP WHERE zip_code = %(z)s", {"z": z})
        _ZIP_CACHE[z] = rows[0]["n"] if rows and rows[0]["n"] else None
    return (z, _ZIP_CACHE[z]) if _ZIP_CACHE[z] else None


_ask_before_zip = ask


def ask(question: str, user_profile: dict | None = None, user_name: str = "app") -> dict:
    """If the question names a Boston ZIP code, tell the agent which neighborhood it is."""
    hit = zip_to_neighborhood(question)
    if hit:
        z, hood = hit
        question = f"{question} (ZIP {z} is in {hood}, Boston)"
        user_profile = {**(user_profile or {}), "neighborhoods": [hood]}
    return _ask_before_zip(question, user_profile, user_name)


# ------------------------------------------------------------------ Competitors for retail + construction (Census business counts by ZIP)
_location_before_sector = location
_SECTOR_CACHE = {}
_SECTOR_SQL = """
WITH ind AS (SELECT industry_key FROM REGRADAR_DB.GOLD.DIM_INDUSTRY WHERE naics_code = %(s)s),
latest AS (SELECT MAX(year_date_key) AS y FROM REGRADAR_DB.GOLD.FACT_BUSINESS_COUNT WHERE industry_key IN (SELECT industry_key FROM ind))
SELECT z.primary_neighborhood_name AS neighborhood, SUM(b.establishments) AS n
FROM REGRADAR_DB.GOLD.FACT_BUSINESS_COUNT b
JOIN REGRADAR_DB.GOLD.DIM_ZIP z ON z.zip_key = b.zip_key
WHERE b.industry_key IN (SELECT industry_key FROM ind) AND b.year_date_key = (SELECT y FROM latest)
GROUP BY 1"""


def competitor_kind(naics_code: str | None) -> str:
    c = str(naics_code or "")
    if c[:3] in ("311", "312", "445", "722"):
        return "food"
    if c[:2] in ("44", "45"):
        return "retail"
    if c[:2] == "23":
        return "construction"
    return "food_proxy"


def location(industry: str, neighborhoods: list[str], naics_code: str | None = None) -> list[dict]:
    """Food businesses keep Boston food licenses; retail and construction use Census counts by ZIP."""
    rows = [dict(r) for r in _location_before_sector(industry, neighborhoods)]
    kind = competitor_kind(naics_code) if naics_code else "food"
    if kind in ("retail", "construction"):
        sector = "44-45" if kind == "retail" else "23"
        if sector not in _SECTOR_CACHE:
            from regradar_core.ai.db import query
            _SECTOR_CACHE[sector] = {r["neighborhood"]: int(r["n"] or 0) for r in query(_SECTOR_SQL, {"s": sector})}
        counts = _SECTOR_CACHE[sector]
        for r in rows:
            n = counts.get(r["neighborhood"])
            r["competitors"] = n
            r["people_per_competitor"] = round(r["residents"] / n) if n else None
    for r in rows:
        r["competitor_kind"] = kind
    return rows
