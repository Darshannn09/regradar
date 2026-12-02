import streamlit as st
import regradar_core as rr

p, hood = st.session_state.profile, st.session_state.neighborhood
st.title("Dashboard")
st.caption(f"At a glance for a {p['business_text']} in {hood}")
rules = rr.match(p["naics_code"])
deadlines = rr.rules(p["naics_code"])
loc = rr.location(p["business_text"], [hood])[0]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Rules that apply", len(rules))
c2.metric("Upcoming deadlines", len(deadlines))
c3.metric("Competitors nearby", loc["competitors"])
c4.metric("People per competitor", loc["people_per_competitor"])
st.subheader("Next deadlines")
st.dataframe(deadlines, use_container_width=True, hide_index=True)
