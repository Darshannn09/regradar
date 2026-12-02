import streamlit as st
import regradar_core as rr

p, hood = st.session_state.profile, st.session_state.neighborhood
st.title("Compliance Brief")
b = rr.brief(p, hood)
st.write(b["summary"])
st.subheader("Rules that apply")
st.dataframe(b["obligations"], use_container_width=True, hide_index=True,
             column_order=["citation", "title", "level", "agency"])
st.subheader("Deadlines")
st.dataframe(b["deadlines"], use_container_width=True, hide_index=True)
st.subheader("Where to open")
st.dataframe(b["location"], use_container_width=True, hide_index=True)
