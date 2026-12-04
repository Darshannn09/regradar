"""RegRadar multi-agent graph (LangGraph).

    question -> router -> [profile matcher] -> specialist node -> verifier -> answer

Routes and their specialist nodes:
    rules      -> rule_retriever -> explainer      "Which rules apply to my cafe?"
    deadlines  -> deadline_tracker                 "What deadlines are coming up?"
    location   -> location_advisor                 "How does Fenway compare to Jamaica Plain?"
    comments   -> comment_analyst                  "What are people saying in comments?"
    changes    -> version_diff                     "How has 29 CFR 1926 changed?"
    data       -> text_to_sql                      "How many rules took effect in 2025?"

Quick test from the repo root:
    python -m agents.graph "I want to open a cafe in Fenway. Which rules apply to me?"
"""
import json
import re
import sys
import time
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agents.sql_tool import answer_with_sql  # noqa: E402
from regradar_core.ai import db  # noqa: E402
from regradar_core.ai.config import MIN_SEARCH_SCORE  # noqa: E402
from regradar_core.ai.llm import chat, chat_json  # noqa: E402
from regradar_core.ai.profile import profile as match_profile  # noqa: E402
from regradar_core.ai.search import match  # noqa: E402

ROUTES = ["rules", "deadlines", "location", "comments", "changes", "data"]
DISCLAIMER = "_General information from public sources, not legal advice._"

# Checked in this order; first match wins. Deterministic and explainable; the LLM is the fallback.
KEYWORD_RULES = [
    ("data", ["how many", "number of", "count of", "average", "total ", "percent", "which agency",
              "top 5", "top 10", "most rules", "per year", "per month"]),
    ("location", ["neighborhood", "compare", "where should", "which area", "location", "better place"]),
    ("comments", ["people saying", "comments say", "comment themes", "what do comments",
                  "commenters", "saying about", "public opinion"]),
    ("changes", ["changed", "change over", "changes to", "version", "amend", "history of", "timeline"]),
    ("deadlines", ["deadline", "due date", "coming up", "take effect", "takes effect", "effective date"]),
    ("rules", ["rule", "regulat", "apply", "comply", "complian", "permit", "require", "must i",
               "law", "obligation"]),
]


class AgentState(TypedDict, total=False):
    question: str
    profile: dict
    route: str
    rules: list
    sql: str
    columns: list
    rows: list
    error: str
    attempts: int
    records: list
    answer: str
    sources: list
    confident: bool
    steps: list


def _step(state, msg):
    return (state.get("steps") or []) + [msg]


def safe(name):
    """A node that crashes shouldn't crash the app: record the error and let the verifier handle it."""
    def wrap(fn):
        def inner(state):
            try:
                return fn(state)
            except Exception as e:  # noqa: BLE001
                msg = str(e).splitlines()[0][:200]
                return {"error": f"{name} failed: {msg}", "steps": _step(state, f"{name}: ERROR {msg}")}
        inner.__name__ = fn.__name__
        return inner
    return wrap


# ---------------------------------------------------------------- router
def llm_route(question):
    out = chat_json(f"""Classify the question into exactly one route.
rules = which regulations apply to a business, or what they require
deadlines = upcoming comment deadlines or effective dates
location = comparing neighborhoods, or where to open a business
comments = what the public said in comments on a rule
changes = how a rule changed over time
data = counts, totals, rankings, or averages over the data
Return JSON like {{"route": "rules"}}.
Question: {question}""")
    route = str(out.get("route", "")).lower().strip()
    return route if route in ROUTES else "rules"


@safe("router")
def router(state):
    q = state["question"].lower()
    for route, words in KEYWORD_RULES:
        if any(w in q for w in words):
            return {"route": route, "steps": _step(state, f"router: {route} (keyword rule)")}
    try:
        route, how = llm_route(state["question"]), "LLM fallback"
    except Exception:  # noqa: BLE001
        route, how = "rules", "default"
    return {"route": route, "steps": _step(state, f"router: {route} ({how})")}


# ---------------------------------------------------------------- profile matcher
@lru_cache(maxsize=1)
def neighborhood_names():
    try:
        return [r["neighborhood_name"] for r in db.query(
            "SELECT neighborhood_name FROM REGRADAR_DB.GOLD.DIM_NEIGHBORHOOD WHERE neighborhood_key <> -1")]
    except Exception:  # noqa: BLE001
        return []


def find_neighborhoods(text):
    t = (text or "").lower()
    return [n for n in neighborhood_names() if n and n.lower() in t]


@safe("profile matcher")
def profile_matcher(state):
    prof = dict(state.get("profile") or {})
    hoods = find_neighborhoods(state["question"])
    if hoods:
        prof["neighborhoods"] = hoods
    elif prof.get("neighborhood") and not prof.get("neighborhoods"):
        prof["neighborhoods"] = [prof["neighborhood"]]
    if prof.get("naics_code"):
        msg = f"profile matcher: using saved profile {prof['naics_code']} {prof.get('naics_title') or ''}"
    else:
        p = match_profile(prof.get("business_text") or state["question"])
        prof.update({k: p.get(k) for k in
                     ("naics_code", "naics_title", "confidence", "business_phrase", "candidates")})
        msg = (f"profile matcher: '{p.get('business_phrase')}' -> {p.get('naics_code')} "
               f"{p.get('naics_title')} (confidence {p.get('confidence')})")
    return {"profile": prof, "steps": _step(state, msg)}


# ---------------------------------------------------------------- rules route
@safe("rule retriever")
def rule_retriever(state):
    prof = state.get("profile") or {}
    text = state["question"]
    for hood in prof.get("neighborhoods") or []:  # place names help location, not rule search
        text = re.sub(re.escape(hood), " ", text, flags=re.I)
    phrase = (prof.get("business_phrase") or "").strip()
    extracted = bool(phrase) and phrase.lower() != state["question"].strip().lower()
    # Trust the industry only if the user named a business, it's a saved profile, or the match is confident
    trusted = bool(prof.get("naics_code")) and (not phrase or extracted or (prof.get("confidence") or 0) >= 0.5)
    if trusted and prof.get("naics_title"):
        if extracted:
            text = re.sub(r"\b" + re.escape(phrase) + r"\b", " ", text, flags=re.I)
        text = f"rules for {prof['naics_title']} businesses: {text}"
    ranked = match(naics_code=prof.get("naics_code") if trusted else None, text=text, limit=30,
                   weights=(0.50, 0.15, 0.35) if trusted else None)
    # Owners must follow federal AND state rules: always include the best Massachusetts match
    ma = [r for r in match(text=text, limit=1, weights=(1.0, 0.0, 0.0), source="mass.gov")
          if (r.get("vec_score") or 0) >= 0.20]
    federal = [r for r in ranked if r.get("source_system") != "mass.gov"][:7]
    rules = federal[:5] + ma[:1] + federal[5:7]
    best = rules[0]["score"] if rules else 0
    return {"rules": rules, "steps": _step(state, f"rule retriever: {len(rules)} rules, {len(ma[:1])} from Massachusetts (best score {best}, best similarity {max([r.get('vec_score') or 0 for r in rules] or [0]):.2f})")}


def summaries_for(doc_numbers):
    if not doc_numbers:
        return {}
    params = {f"d{i}": d for i, d in enumerate(doc_numbers)}
    try:
        rows = db.query(
            "SELECT document_number, summary, obligations FROM REGRADAR_DB.AI.RULE_SUMMARIES "
            "WHERE document_number IN (" + ", ".join(f"%({k})s" for k in params) + ") "
            "QUALIFY ROW_NUMBER() OVER (PARTITION BY document_number ORDER BY created_at DESC) = 1", params)
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for r in rows:
        obl = r.get("obligations")
        if isinstance(obl, str):
            try:
                obl = json.loads(obl)
            except json.JSONDecodeError:
                obl = [obl]
        out[r["document_number"]] = {"summary": r.get("summary"), "obligations": obl or []}
    return out


@safe("explainer")
def explainer(state):
    rules = (state.get("rules") or [])[:6]
    if not rules:
        return {"answer": "", "sources": [], "steps": _step(state, "explainer: no rules to explain")}
    sums = summaries_for([r["document_number"] for r in rules])
    blocks, sources = [], []
    for i, r in enumerate(rules, 1):
        s = sums.get(r["document_number"], {})
        body = s.get("summary") or r.get("snippet") or ""
        obl = "; ".join(s.get("obligations") or [])
        blocks.append(
            f"[{i}] {r.get('title')} | {r.get('agency') or r.get('jurisdiction')} | "
            f"{r.get('document_type') or ''} | published {r.get('published') or 'n/a'} | "
            f"comment deadline {r.get('comment_deadline') or 'none'}\n    {body}"
            + (f"\n    Obligations: {obl}" if obl else ""))
        sources.append({"n": i, "document_number": r["document_number"], "title": r.get("title"),
                        "agency": r.get("agency"), "jurisdiction": r.get("jurisdiction"),
                        "url": r.get("url"), "published": r.get("published"),
                        "comment_deadline": r.get("comment_deadline"), "score": r.get("score"),
                        "summary": (s.get("summary") or r.get("snippet") or "")[:300]})
    prof = state.get("profile") or {}
    business = f"{prof.get('naics_title') or 'unknown'} (NAICS {prof.get('naics_code') or '?'})"
    if prof.get("neighborhoods"):
        business += f" in {', '.join(prof['neighborhoods'])}, Boston"
    answer = chat(f"""You are RegRadar, helping a small-business owner understand regulations.
Answer the question using ONLY the numbered sources below.
- Cite every claim with its source number in brackets, like [2].
- Write one bullet per source: what it is and what it could mean for this business, ending with its citation like [2].
- If a source probably targets other businesses (for example food manufacturers), say so in its bullet.
- If a rule applies only under a condition (for example, only stores that accept SNAP, or only chains with 20+ locations), state that condition instead of saying the business must comply.
- Point out Massachusetts rules and open comment deadlines when the sources include them.
- One intro sentence, then the bullets. Plain English, no legal jargon.

Business: {business}
Question: {state['question']}

Sources:
""" + "\n".join(blocks))
    return {"answer": answer, "sources": sources,
            "steps": _step(state, f"explainer: answered from {len(sources)} sources "
                                  f"({len(sums)} with precomputed summaries)")}


# ---------------------------------------------------------------- other specialists
@safe("deadline tracker")
def deadline_tracker(state):
    from regradar_core.api import rules as api_rules  # Shreya's SQL function
    prof = state.get("profile") or {}
    items = api_rules(prof.get("naics_code"), days=60) or []
    if items:
        lines = [f"- {d.get('date')}: {d.get('title')} ({d.get('deadline_type')})" for d in items[:8]]
        answer = f"Upcoming dates for {prof.get('naics_title') or 'your business'}:\n" + "\n".join(lines)
    else:
        answer = "I found no comment deadlines or effective dates in the next 60 days for this industry."
    sources = [{"n": i, "title": d.get("title"), "url": d.get("url")} for i, d in enumerate(items[:8], 1)]
    return {"answer": answer, "records": items, "sources": sources,
            "steps": _step(state, f"deadline tracker: {len(items)} dates")}


def _income_context(hoods):
    """Boston reference figures so the model can't misjudge income direction."""
    import statistics
    try:
        rows = db.query("""
            SELECT n.neighborhood_name AS name, f.median_household_income AS income
            FROM REGRADAR_DB.GOLD.FACT_NEIGHBORHOOD_PROFILE f
            JOIN REGRADAR_DB.GOLD.DIM_NEIGHBORHOOD n ON n.neighborhood_key = f.neighborhood_key
            WHERE f.median_household_income IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (PARTITION BY n.neighborhood_name ORDER BY f.snapshot_date_key DESC) = 1""")
    except Exception:  # noqa: BLE001
        return {}
    if not rows:
        return {}
    ranked = sorted(rows, key=lambda r: float(r["income"]), reverse=True)
    rank = {r["name"]: i + 1 for i, r in enumerate(ranked)}
    return {"median_income_across_boston_neighborhoods": round(statistics.median(float(r["income"]) for r in rows)),
            "neighborhoods_ranked": len(rows),
            "income_rank_high_to_low": {h: rank.get(h) for h in hoods}}


@safe("location advisor")
def location_advisor(state):
    from regradar_core.api import location as api_location  # Shreya's SQL function
    prof = state.get("profile") or {}
    hoods = prof.get("neighborhoods") or []
    if not hoods:
        return {"error": "no neighborhoods named (try: compare Fenway and Jamaica Plain)",
                "steps": _step(state, "location advisor: no neighborhoods found")}
    rows = api_location(prof.get("naics_code"), hoods) or []
    code = str(prof.get("naics_code") or "")
    food = code.startswith(("72", "445", "311", "4244"))
    supply = ("competitors (licensed food businesses)" if food else
              "food businesses (from food licenses; they are NOT direct competitors for this business)")
    answer = chat(f"""Compare these Boston neighborhoods for a {prof.get('naics_title') or 'small business'}.
Use ONLY the numbers given. Explain the trade-off between demand (residents, students, transit)
and the {supply}, in 3-5 sentences. Do not invent numbers.
Judge income as high or low ONLY against the Boston figures below, never on your own.
Boston figures: {json.dumps(_income_context(hoods), default=str)}
Data: {json.dumps(rows, default=str)}""")
    return {"answer": answer, "records": rows,
            "sources": [{"n": 1, "title": "RegRadar location star: Census ACS, College Scorecard, MBTA, Analyze Boston"}],
            "steps": _step(state, f"location advisor: compared {', '.join(hoods)}")}


@safe("comment analyst")
def comment_analyst(state):
    from regradar_core.api import comments as api_comments  # themes from AI.COMMENT_THEMES
    prof = state.get("profile") or {}
    rules = match(naics_code=prof.get("naics_code"), text=state["question"], limit=15)
    id_col = db.pick("SILVER", "REGS_GOV_DOCUMENTS", ["REGS_GOV_ID", "ID", "DOCUMENT_ID"])
    fr_col = db.pick("SILVER", "REGS_GOV_DOCUMENTS", ["FR_DOC_NUM", "FR_DOCUMENT_NUMBER"])
    docs = [r["document_number"] for r in rules]
    if not (id_col and fr_col and docs):
        return {"error": "no matching Regulations.gov documents",
                "steps": _step(state, "comment analyst: nothing to look up")}
    params = {f"d{i}": d for i, d in enumerate(docs)}
    links = db.query(f"SELECT {fr_col} AS fr, {id_col} AS rid FROM REGRADAR_DB.SILVER.REGS_GOV_DOCUMENTS "
                     f"WHERE {fr_col} IN (" + ", ".join(f"%({k})s" for k in params) + ")", params)
    by_fr = {}
    for link in links:
        by_fr.setdefault(link["fr"], []).append(link["rid"])
    for r in rules:
        for rid in by_fr.get(r["document_number"], []):
            c = api_comments(rid) or {}
            if c.get("themes"):
                answer = chat(f"""Summarize what the public said about this rule, using ONLY these themes.
Mention the biggest themes first, with their comment counts. 3-5 sentences.
Rule: {r.get('title')}
Themes: {json.dumps(c['themes'], default=str)}""")
                return {"answer": answer, "records": c["themes"],
                        "sources": [{"n": 1, "document_number": r["document_number"],
                                     "title": r.get("title"), "url": r.get("url")}],
                        "steps": _step(state, f"comment analyst: themes for {rid}")}
    return {"error": "no comment themes available for the matching rules",
            "steps": _step(state, "comment analyst: no themes found")}


CFR_RE = re.compile(r"\b(\d{1,2})\s*C\.?\s?F\.?\s?R\.?\s*(?:part\s*)?(\d{1,4})\b", re.I)


@safe("version diff")
def version_diff(state):
    from regradar_core.api import diff as api_diff  # CFR history from FACT_CFR_CHANGE
    m = CFR_RE.search(state["question"])
    if not m:
        return {"error": "name a CFR part, for example 29 CFR 1926",
                "steps": _step(state, "version diff: no CFR citation found")}
    target = f"{m.group(1)} CFR {m.group(2)}"
    d = api_diff(target) or {}
    if not (d.get("versions") or d.get("changes")):
        return {"error": f"no version history stored for {target}",
                "steps": _step(state, f"version diff: nothing for {target}")}
    data = json.dumps({"versions": (d.get("versions") or [])[:40], "changes": (d.get("changes") or [])[:40]},
                      default=str)[:6000]
    answer = chat(f"""Summarize how {target} changed over time, using ONLY this data.
Say how many changes there were, when they happened, and how many were substantive. 3-5 sentences.
Data: {data}""")
    return {"answer": answer, "records": d.get("changes") or [],
            "sources": [{"n": 1, "title": f"eCFR version history of {target}"}],
            "steps": _step(state, f"version diff: {target}")}


@safe("text-to-SQL")
def text_to_sql(state):
    r = answer_with_sql(state["question"])
    answer = ""
    if r["rows"] and not r["error"]:
        preview = [dict(zip(r["columns"], row)) for row in r["rows"][:20]]
        answer = chat(f"""Question: {state['question']}
Result from our Snowflake warehouse: {json.dumps(preview, default=str)}
Answer the question in one or two plain sentences using ONLY these numbers. Do not round them.
If this result does not actually answer the question (for example, it asks about the future), reply exactly: The data doesn't answer this.""")
    return {"sql": r["sql"], "columns": r["columns"], "rows": r["rows"], "error": r["error"],
            "attempts": r["attempts"], "answer": answer,
            "steps": _step(state, f"text-to-SQL: {r['attempts']} attempt(s), {len(r['rows'])} rows"
                                  + (f", error: {r['error']}" if r["error"] else ""))}


# ---------------------------------------------------------------- verifier
NUM_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def _numbers(text):
    return {n.replace(",", "") for n in NUM_RE.findall(str(text or ""))}


def unsupported_numbers(answer, rows, question=""):
    """Numbers in the answer that appear neither in the SQL result nor in the question."""
    allowed = _numbers(" ".join(str(v) for row in rows for v in row)) | _numbers(question)
    allowed_f = []
    for a in allowed:
        try:
            allowed_f.append(float(a))
        except ValueError:
            pass
    bad = []
    for n in _numbers(answer):
        try:
            x = float(n)
        except ValueError:
            continue
        if not any(abs(x - a) <= max(0.05, 0.005 * abs(a)) for a in allowed_f):
            bad.append(n)
    return bad


def _format_rows(cols, rows, n=10):
    if not rows:
        return ""
    if len(rows) == 1 and len(rows[0]) == 1:
        return f"The result is {rows[0][0]}."
    return "Result:\n" + "\n".join("- " + ", ".join(f"{c}: {v}" for c, v in zip(cols, r)) for r in rows[:n])


def _sources_answer(sources):
    lines = [f"- {x.get('title')} ({x.get('agency') or x.get('jurisdiction') or 'source'})"
             + (f": {x['summary']}" if x.get("summary") else "") + f" [{x['n']}]" for x in sources]
    return "These rules matched your business:\n" + "\n".join(lines)


def verifier(state):
    route, answer = state.get("route"), (state.get("answer") or "").strip()
    reasons, notes = [], []
    if state.get("error"):
        reasons.append(state["error"])
    if route == "data" and not state.get("error"):
        if re.search(r"(?i)data doesn.t answer", answer):
            reasons.append("the data doesn't answer the question")
        elif not state.get("rows"):
            reasons.append("the query returned no rows")
        else:
            bad = unsupported_numbers(answer, state["rows"], state["question"])
            if bad or not answer:
                answer = _format_rows(state.get("columns") or [], state["rows"])
                notes.append(f"rewrote the answer from the raw result (unsupported numbers: {bad})")
    elif route == "rules" and not state.get("error"):
        rules = state.get("rules") or []
        best = max((r.get("vec_score") or 0 for r in rules), default=0)
        if best < MIN_SEARCH_SCORE:
            reasons.append(f"no closely matching rules (best similarity {best:.2f})")
        valid = set(range(1, len(state.get("sources") or []) + 1))
        answer = re.sub(r"\[(\d+)\]", lambda m: m.group(0) if int(m.group(1)) in valid else "", answer)
        answer = re.sub(r"(?i)the sources i found don.t answer this\.?\s*", "", answer).strip()
        if re.search(r"(?i)(do(es)? not|don.t) (contain|include|provide|mention) (any )?information", answer):
            reasons.append("the sources don't contain the answer")
        cited = {int(c) for c in re.findall(r"\[(\d+)\]", answer)} & valid
        if not cited and state.get("sources") and not reasons:
            answer = _sources_answer(state["sources"])
            notes.append("model gave no citations, so the answer was built from the sources")
    elif not answer and not reasons:
        reasons.append("no data found")

    confident = not reasons
    if not confident:
        answer = f"I'm not sure: {'; '.join(reasons)}." + (f"\n\n{answer}" if answer else "")
    if route in ("rules", "deadlines", "comments", "changes") and answer:
        answer += f"\n\n{DISCLAIMER}"
    msg = "verifier: " + ("confident" if confident else f"NOT confident ({'; '.join(reasons)})")
    if notes:
        msg += f"; {'; '.join(notes)}"
    return {"answer": answer, "confident": confident, "steps": _step(state, msg)}


# ---------------------------------------------------------------- graph
def _after_router(state):
    return {"data": "text_to_sql", "changes": "version_diff"}.get(state.get("route"), "profile_matcher")


def _after_profile(state):
    return {"rules": "rule_retriever", "deadlines": "deadline_tracker", "location": "location_advisor",
            "comments": "comment_analyst"}.get(state.get("route"), "rule_retriever")


def build_graph():
    g = StateGraph(AgentState)
    for name, fn in [("router", router), ("profile_matcher", profile_matcher),
                     ("rule_retriever", rule_retriever), ("explainer", explainer),
                     ("deadline_tracker", deadline_tracker), ("location_advisor", location_advisor),
                     ("comment_analyst", comment_analyst), ("version_diff", version_diff),
                     ("text_to_sql", text_to_sql), ("verifier", verifier)]:
        g.add_node(name, fn)
    g.add_edge(START, "router")
    g.add_conditional_edges("router", _after_router,
                            {"profile_matcher": "profile_matcher", "text_to_sql": "text_to_sql",
                             "version_diff": "version_diff"})
    g.add_conditional_edges("profile_matcher", _after_profile,
                            {"rule_retriever": "rule_retriever", "deadline_tracker": "deadline_tracker",
                             "location_advisor": "location_advisor", "comment_analyst": "comment_analyst"})
    g.add_edge("rule_retriever", "explainer")
    for node in ["explainer", "deadline_tracker", "location_advisor", "comment_analyst",
                 "version_diff", "text_to_sql"]:
        g.add_edge(node, "verifier")
    g.add_edge("verifier", END)
    return g.compile()


_GRAPH = None


def log_chat(user_name, question, r):
    try:
        db.query("INSERT INTO REGRADAR_DB.APP.CHAT_LOG (USER_NAME, QUESTION, ROUTE, SQL_TEXT, ANSWER, "
                 "LATENCY_S, CONFIDENT) VALUES (%(u)s, %(q)s, %(r)s, %(s)s, %(a)s, %(l)s, %(c)s)",
                 {"u": user_name, "q": question, "r": r["route"], "s": r["sql"], "a": r["answer"][:10000],
                  "l": r["latency_s"], "c": r["confident"]})
    except Exception as e:  # noqa: BLE001  logging must never break an answer
        print(f"(chat log skipped: {e})")


def ask(question, profile=None, user_name="demo"):
    """The contract function: answer, route, sql, rows, sources, confident (+ columns, records, steps)."""
    global _GRAPH
    _GRAPH = _GRAPH or build_graph()
    t0 = time.time()
    out = _GRAPH.invoke({"question": question, "profile": profile or {}, "steps": []})
    result = {"answer": out.get("answer", ""), "route": out.get("route"), "sql": out.get("sql"),
              "columns": out.get("columns") or [], "rows": out.get("rows") or [],
              "records": out.get("records") or [], "sources": out.get("sources") or [],
              "confident": bool(out.get("confident")), "profile": out.get("profile") or {},
              "steps": out.get("steps") or [], "latency_s": round(time.time() - t0, 2)}
    log_chat(user_name, question, result)
    return result


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "I want to open a cafe in Fenway. Which rules apply to me?"
    r = ask(q, user_name="cli")
    print("=" * 78)
    print(f"QUESTION: {q}\nROUTE: {r['route']}   CONFIDENT: {r['confident']}   TIME: {r['latency_s']}s")
    print("-" * 78)
    for s in r["steps"]:
        print(f"  {s}")
    if r["sql"]:
        print("-" * 78 + f"\nSQL:\n{r['sql']}")
    print("-" * 78 + f"\nANSWER:\n{r['answer']}")
    if r["sources"]:
        print("-" * 78 + "\nSOURCES:")
        for s in r["sources"]:
            print(f"  [{s.get('n')}] {s.get('document_number') or ''} {s.get('title') or ''}  {s.get('url') or ''}")
