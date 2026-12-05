import re
import time

import streamlit as st
import regradar_core as rr

p, hood = st.session_state.profile, st.session_state.neighborhood
is_food = str(p["naics_code"])[:3] in ("311", "312", "445", "722")
st.title("Ask RegRadar")
st.caption("Ask in plain English. Every answer shows the route, the SQL and the sources.")

OUTSIDE = re.compile(r"\b(permits?|licen[cs]es?|zoning|insurance|tax(es)?|fees?|funding|loans?|inspections?)\b", re.I)
LEGAL = re.compile(r"\b(compliant|non-?compliant|in compliance|fined|fines|penalt(y|ies)|sued|lawsuit|legal advice|violat\w*)\b", re.I)
OVERVIEW = re.compile(r"(what (all )?(should|shud|do|must) i (need to )?know|what do i need|can i (open|start)|i (want|plan|am planning) to (open|start)|planning to (open|start)|overview|everything|get started|checklist|requirements)", re.I)
WHERE = re.compile(r"(where (should|shud|can|do) i (open|start|put|locate)|which neighbou?rhood|best (place|area|neighbou?rhood|location))", re.I)
SUGGEST = ["What should I know before opening?", "Where should I open?",
           "Which rules apply to me?", "How many food establishments are in Fenway?"]


def overview_answer():
    t0 = time.time()
    rules = (rr.match(p["naics_code"])[:5] if is_food else
             rr.match(None, f"{p['business_text']} {p['naics_title']} consumer products")[:5])
    deadlines = rr.rules(p["naics_code"])
    loc = (rr.location(p["business_text"], [hood], p["naics_code"]) or [{}])[0]
    kind = rr.competitor_kind(p["naics_code"])
    out = [f"**What a {p['business_text']} in {hood} should know** "
           f"(industry: NAICS {p['naics_code']}, {p['naics_title']})", "", "**Rules that apply most** (full list in My Rules):"]
    for r in rules:
        name = f"[{r['citation']}]({r['url']})" if r.get("url") else r["citation"]
        out.append(f"- {name}: {r['title']} ({r['level']}, {r['agency']})")
    out += ["", "**Deadlines in the next 60 days:**"]
    out += [f"- {d['date']}: {d['title']} ({d['deadline_type'].lower()}, {d['agency']})" for d in deadlines] \
        or ["- None found for this business."]
    comp = {"food": "competitors", "retail": "retail businesses", "construction": "construction businesses"}.get(kind)
    count = f", {loc.get('competitors')} {comp}" if comp and loc.get("competitors") is not None else ""
    out += ["", f"**{hood} at a glance:** {loc.get('residents', 0):,} residents, {loc.get('students', 0):,} students nearby, "
                f"{loc.get('stations', 0)} transit stations{count}."]
    return {"answer": "\n".join(out), "route": "overview (rules + deadlines + location)", "sql": None,
            "sources": ["My Rules", "deadlines", "Location data"], "confident": True,
            "latency_s": round(time.time() - t0, 2)}


def where_answer():
    t0 = time.time()
    rows = [r for r in rr.location(p["business_text"], rr.neighborhoods())
            if r["residents"] >= 5000 and r["people_per_competitor"]]
    rows.sort(key=lambda r: r["people_per_competitor"], reverse=True)
    unit = "competitor" if is_food else "food business"
    out = [f"**Where to open a {p['business_text']}:** neighborhoods with 5,000+ residents, ranked by people per {unit} "
           "(more people per business means less competition):", ""]
    for i, r in enumerate(rows[:3], 1):
        out.append(f"{i}. **{r['neighborhood']}**: {r['residents']:,} residents, {r['people_per_competitor']} people per {unit}, "
                   f"{r['stations']} transit stations, {r['students']:,} students nearby")
    if not is_food:
        out += ["", "_Business counts come from Boston food licenses, so for a non-food business they show how busy "
                    "an area is, not your direct competitors._"]
    out += ["", "Compare any neighborhoods side by side in **Location Advisor**."]
    return {"answer": "\n".join(out), "route": "location ranking (all 26 neighborhoods)", "sql": None,
            "sources": ["Census ACS", "College Scorecard", "MBTA", "Analyze Boston"], "confident": True,
            "latency_s": round(time.time() - t0, 2)}


def general_guidance(q, facts):
    """Direct answer from the local model, grounded in RegRadar's facts; None if the model is unavailable."""
    import os
    import requests
    prompt = ("You are RegRadar, an assistant for small business owners in Massachusetts.\n"
              f"Owner's question: {q}\n\nFacts from RegRadar's data for this owner:\n{facts}\n\n"
              "Answer the question directly in at most 150 words. Use the facts when they are relevant and name the "
              "rule citation when you use one. If the question needs information that is not in the facts (for example "
              "city permits, licenses, zoning, taxes or financing), give practical general guidance and say the owner "
              "should confirm with the City of Boston or mass.gov. Never invent numbers, dates, fees or rule citations.")
    try:
        resp = requests.post(os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/generate",
                             json={"model": os.getenv("REGRADAR_LLM_MODEL", "qwen2.5:7b"), "prompt": prompt,
                                   "stream": False, "options": {"temperature": 0.2}}, timeout=90)
        return (resp.json().get("response") or "").strip() or None
    except Exception:  # noqa: BLE001
        return None


def with_guidance(q, ov):
    t0 = time.time()
    g = general_guidance(q, ov["answer"])
    if g:
        ov = dict(ov)
        ov["answer"] = ("**Answer** _(general guidance from our local model, built on the facts below; "
                        "confirm specifics with the City of Boston or mass.gov)_\n\n" + g +
                        "\n\n---\n\n**What our data says for your business**\n\n" + ov["answer"])
        ov["route"] = ov["route"] + " + general guidance"
        ov["latency_s"] = round(ov["latency_s"] + time.time() - t0, 2)
    return ov


st.session_state.setdefault("chat", [])
for turn in st.session_state.chat:
    with st.chat_message("user"):
        st.write(turn["q"])
    with st.chat_message("assistant"):
        r = turn["r"]
        st.markdown(r["answer"])
        st.caption(f"Route: {r['route']} · Sources: {', '.join(r['sources'])} · {r['latency_s']} s"
                   + ("" if r["confident"] else " · ⚠ not confident"))
        links = [s for s in (r.get("source_details") or []) if isinstance(s, dict) and s.get("url")]
        if links:
            st.markdown("Sources: " + " · ".join(f"[{s.get('document_number') or s.get('title')}]({s['url']})" for s in links))
        if r.get("sql"):
            with st.expander("SQL and result"):
                st.code(r["sql"], language="sql")
                st.dataframe(r["rows"], hide_index=True)
        if r.get("steps"):
            with st.expander("How the agent answered"):
                for s in r["steps"]:
                    st.write(f"- {s}")

picked = None
if not st.session_state.chat:
    st.caption("Try one of these:")
    for col, sq in zip(st.columns(len(SUGGEST)), SUGGEST):
        if col.button(sq, width="stretch"):
            picked = sq
elif st.button("Clear chat"):
    st.session_state.chat = []
    st.rerun()

q = st.chat_input("Ask about rules, deadlines, bills or neighborhoods…") or picked
if q:
    hit = rr.zip_to_neighborhood(q)
    if hit:
        hood = hit[1]  # a ZIP code in the question wins over the sidebar neighborhood
    try:  # a business named in the question wins over the sidebar business
        from regradar_core.ai.profile import business_phrase
        phrase = (business_phrase(q) or "").strip()
    except Exception:  # noqa: BLE001
        phrase = ""
    generic = {"shop", "store", "business", "company", "a", "an", "the", "my"}
    overlap = (set(re.findall(r"[a-z]+", phrase.lower())) & set(re.findall(r"[a-z]+", p["business_text"].lower()))) - generic
    if phrase and not overlap and phrase.lower() != q.strip().lower() and len(phrase) <= 40:
        p = {**rr.profile(phrase), "neighborhoods": [hood]}
        is_food = str(p["naics_code"])[:3] in ("311", "312", "445", "722")
    if LEGAL.search(q):
        r = dict(overview_answer())
        r["answer"] = ("**RegRadar can't tell you whether your business is compliant or will be fined.** That depends on "
                       "your specific facts, and only the agency or a lawyer can judge it. Here is what to check: the rules "
                       "that apply to your business and the deadlines coming up.\n\n" + r["answer"])
        r["route"] = "overview (legal judgment: not answered)"
    elif OVERVIEW.search(q) or OUTSIDE.search(q):
        with st.spinner("Answering… (local model, about 10–20 s)"):
            r = with_guidance(q, overview_answer())
    elif WHERE.search(q):
        r = where_answer()
    else:
        with st.spinner("Thinking… (local model, about 10–20 s)"):
            agent_profile = p if (p.get("confidence") or 0) >= 0.6 else {"neighborhoods": [hood]}
            r = rr.ask(q, agent_profile, st.session_state.user)
            if not r.get("confident"):  # safety net: agent not confident, answer from our data instead
                ov = overview_answer()
                ov["answer"] = "_The agent wasn't confident about this question, so this answer is built from our data._\n\n" + ov["answer"]
                ov["route"] = "overview (agent not confident)"
                r = with_guidance(q, ov)
    st.session_state.chat.append({"q": q, "r": r})
    st.rerun()
