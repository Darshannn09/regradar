import streamlit as st
import regradar_core as rr

p, hood = st.session_state.profile, st.session_state.neighborhood
st.title("Compliance Brief")
b = rr.brief(p, hood)
st.write(b["summary"])
st.subheader("Rules that apply")
if b["obligations"]:
    st.dataframe(b["obligations"], width="stretch", hide_index=True,
                 column_order=["citation", "title", "level", "agency"])
else:
    st.info("No rules matched this business.")
st.subheader("Deadlines (next 60 days)")
if b["deadlines"]:
    st.dataframe(b["deadlines"], width="stretch", hide_index=True,
                 column_order=["date", "deadline_type", "title", "agency", "why", "url"],
                 column_config={"url": st.column_config.LinkColumn("Link"), "why": "Why listed"})
else:
    st.info("No upcoming deadlines for your business in the next 60 days.")
st.subheader("Where to open")
st.dataframe(b["location"], width="stretch", hide_index=True)
