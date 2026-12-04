import streamlit as st
import regradar_core as rr

p, hood = st.session_state.profile, st.session_state.neighborhood
is_food = str(p["naics_code"])[:3] in ("311", "312", "445", "722")
st.title("Dashboard")
st.caption(f"At a glance for a {p['business_text']} in {hood}")
rules = rr.match(p["naics_code"])
deadlines = rr.rules(p["naics_code"])
loc = (rr.location(p["business_text"], [hood]) or [{}])[0]
ppc = loc.get("people_per_competitor")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Rules that apply", len(rules))
c2.metric("Deadlines, next 60 days", len(deadlines))
c3.metric("Competitors nearby" if is_food else "Food businesses nearby", loc.get("competitors", 0))
c4.metric("People per competitor" if is_food else "People per food business", ppc if ppc else "—")
if not is_food:
    st.caption("Business counts come from Boston food licenses, so they cover food businesses only.")

# Data pipeline health (Airflow writes one row per run to APP.PIPELINE_RUNS)
try:
    run = rr.pipeline_status()
except Exception as e:  # noqa: BLE001  the dashboard must load even if the run log is unavailable
    run, err = None, e
with st.container(border=True):
    if run:
        last = run["last"]
        icon = "✅" if last["status"] == "success" else "❌"
        st.markdown(f"**Data pipeline** · {icon} last run **{last['status']}** · "
                    f"finished {last['finished']} ({last['ago']}) · took {last['took']}")
        ok = run["last_success"]
        if last["status"] != "success" and ok:
            st.caption(f"Data is from the last successful run: {ok['finished']} ({ok['ago']}).")
        st.caption("Airflow DAG `regradar_daily`: fetch → validate → bronze → dbt build + tests → AI enrichment")
    else:
        st.markdown("**Data pipeline** · no runs recorded yet")

st.subheader("Next deadlines")
if deadlines:
    st.dataframe(deadlines, width="stretch", hide_index=True,
                 column_order=["date", "deadline_type", "title", "agency", "why", "url"],
                 column_config={"url": st.column_config.LinkColumn("Link"), "why": "Why listed"})
else:
    st.info("No upcoming deadlines for your business in the next 60 days.")
