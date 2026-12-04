import streamlit as st
import regradar_core as rr

p, user = st.session_state.profile, st.session_state.user
st.title("My Rules")
st.caption(f"Rules that apply to NAICS {p['naics_code']} ({p['naics_title']}), ranked by relevance")
level = st.segmented_control("Level", ["All", "Federal", "MA"], default="All")
rows = [r for r in rr.match(p["naics_code"]) if level in (None, "All") or r["level"] == level]
if rows:
    st.caption("Tick rules to save them to your list.")
    event = st.dataframe(rows, width="stretch", hide_index=True, key="rules_table",
                         on_select="rerun", selection_mode="multi-row",
                         column_order=["citation", "title", "level", "agency", "score", "url"],
                         column_config={"url": st.column_config.LinkColumn("Link"),
                                        "score": st.column_config.ProgressColumn("Relevance", min_value=0, max_value=1)})
    picked = [rows[i] for i in event.selection.rows]
    if st.button(f"Save {len(picked)} selected rule(s)", disabled=not picked, type="primary"):
        for r in picked:
            rr.save_rule(user, r["citation"])
        st.success(f"Saved {len(picked)} rule(s) to Snowflake (APP.SAVED_RULES).")
else:
    st.info(f"No {level} rules matched this business.")

st.subheader("Your saved rules")
saved = rr.saved_rules(user)
if saved:
    ev2 = st.dataframe(saved, width="stretch", hide_index=True, key="saved_table",
                       on_select="rerun", selection_mode="multi-row",
                       column_order=["citation", "title", "saved_at", "url"],
                       column_config={"url": st.column_config.LinkColumn("Link"), "saved_at": "Saved"})
    gone = [saved[i] for i in ev2.selection.rows]
    if st.button(f"Remove {len(gone)} selected", disabled=not gone):
        for r in gone:
            rr.unsave_rule(user, r["citation"])
        st.rerun()
else:
    st.caption("Nothing saved yet. Tick rules above and click Save.")

st.subheader("Upcoming deadlines (next 60 days)")
deadlines = rr.rules(p["naics_code"])
if deadlines:
    st.dataframe(deadlines, width="stretch", hide_index=True,
                 column_order=["date", "deadline_type", "title", "agency", "why", "url"],
                 column_config={"url": st.column_config.LinkColumn("Link"), "why": "Why listed"})
else:
    st.info("No upcoming deadlines for your business in the next 60 days.")
