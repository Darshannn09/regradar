import re
import time

import streamlit as st
import regradar_core as rr

p, hood = st.session_state.profile, st.session_state.neighborhood
is_food = str(p["naics_code"])[:3] in ("311", "312", "445", "722")
st.title("Ask RegRadar")
st.caption("Ask in plain English. Every answer shows the route, the SQL and the sources.")

OVERVIEW = re.compile(r"(what (all )?(should|shud|do|must) i (need to )?know|overview|everything|get started|checklist)", re.I)
WHERE = re.compile(r"(where (should|shud|can|do) i (open|start|put|locate)|which neighbou?rhood|best (place|area|neighbou?rhood|location))", re.I)
SUGGEST = ["What should I know before opening?", "Where should I open?",
           "Which rules apply to me?", "How many food establishments are in Fenway?"]


def overview_answer():
    t0 = time.time()
    rules = (rr.match(p["naics_code"])[:5] if is_food else
             rr.match(None, f"{p['business_text']} {p['naics_title']} consumer products")[:5])
    deadlines = rr.rules(p["naics_code"])
    loc = (rr.location(p["business_text"], [hood]) or [{}])[0]
    out = [f"**What a {p['business_text']} in {hood} should know** "
           f"(industry: NAICS {p['naics_code']}, {p['naics_title']})", "", "**Rules that apply most** (full list in My Rules):"]
    for r in rules:
        name = f"[{r['citation']}]({r['url']})" if r.get("url") else r["citation"]
        out.append(f"- {name}: {r['title']} ({r['level']}, {r['agency']})")
    out += ["", "**Deadlines in the next 60 days:**"]
    out += [f"- {d['date']}: {d['title']} ({d['deadline_type'].lower()}, {d['agency']})" for d in deadlines] \
        or ["- None found for this business."]
    comp = "competitors" if is_food else "food businesses"
    out += ["", f"**{hood} at a glance:** {loc.get('residents', 0):,} residents, {loc.get('students', 0):,} students nearby, "
                f"{loc.get('stations', 0)} transit stations, {loc.get('competitors', 0)} {comp}."]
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
    if phrase and phrase.lower() != q.strip().lower() and phrase.lower() != p["business_text"].lower() and len(phrase) <= 40:
        p = {**rr.profile(phrase), "neighborhoods": [hood]}
        is_food = str(p["naics_code"])[:3] in ("311", "312", "445", "722")
    if OVERVIEW.search(q):
        r = overview_answer()
    elif WHERE.search(q):
        r = where_answer()
    else:
        with st.spinner("Thinking… (local model, about 10–20 s)"):
            agent_profile = p if (p.get("confidence") or 0) >= 0.6 else {"neighborhoods": [hood]}
            r = rr.ask(q, agent_profile, st.session_state.user)
    st.session_state.chat.append({"q": q, "r": r})
    st.rerun()
