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
