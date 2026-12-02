import streamlit as st
import regradar_core as rr

p = st.session_state.profile
st.title("My Rules")
st.caption(f"Rules that apply to NAICS {p['naics_code']} ({p['naics_title']}), ranked by relevance")
level = st.segmented_control("Level", ["All", "Federal", "MA"], default="All")
rows = [r for r in rr.match(p["naics_code"]) if level in (None, "All") or r["level"] == level]
st.dataframe(rows, use_container_width=True, hide_index=True,
             column_order=["citation", "title", "level", "agency", "score", "url"],
             column_config={"url": st.column_config.LinkColumn("Link"), "score": st.column_config.ProgressColumn("Relevance", min_value=0, max_value=1)})
st.subheader("Upcoming deadlines")
st.dataframe(rr.rules(p["naics_code"]), use_container_width=True, hide_index=True,
             column_config={"url": st.column_config.LinkColumn("Link")})
