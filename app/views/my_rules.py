import streamlit as st
import regradar_core as rr

p = st.session_state.profile
st.title("My Rules")
st.caption(f"Rules that apply to NAICS {p['naics_code']} ({p['naics_title']}), ranked by relevance")
level = st.segmented_control("Level", ["All", "Federal", "MA"], default="All")
rows = [r for r in rr.match(p["naics_code"]) if level in (None, "All") or r["level"] == level]
if rows:
    st.dataframe(rows, width="stretch", hide_index=True,
                 column_order=["citation", "title", "level", "agency", "score", "url"],
                 column_config={"url": st.column_config.LinkColumn("Link"),
                                "score": st.column_config.ProgressColumn("Relevance", min_value=0, max_value=1)})
else:
    st.info(f"No {level} rules matched this business.")
st.subheader("Upcoming deadlines (next 60 days)")
deadlines = rr.rules(p["naics_code"])
if deadlines:
    st.dataframe(deadlines, width="stretch", hide_index=True,
                 column_order=["date", "deadline_type", "title", "agency", "why", "url"],
                 column_config={"url": st.column_config.LinkColumn("Link"), "why": "Why listed"})
else:
    st.info("No upcoming deadlines for your business in the next 60 days.")
