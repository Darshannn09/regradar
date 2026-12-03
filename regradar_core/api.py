"""The 8 RegRadar service functions (the contract agreed by the team).

Day 1: every function returns realistic FAKE data, so the app can be built now.
Days 2-3: each owner replaces the body of their function with the real logic,
keeping the same name, arguments and return shape.

    profile, match, ask        -> Pranjal (AI)
    rules, diff, comments,
    location, brief            -> Shreya (SQL + assembly)

Set REGRADAR_FAKE=0 in .env to switch a function to its real version once it exists.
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
