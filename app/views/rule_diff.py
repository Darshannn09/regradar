import streamlit as st
import regradar_core as rr

st.title("Rule-Diff Timeline")
st.caption("How often a rule changes, and how many changes were substantive")
part = st.selectbox("Rule", ["29 CFR 1926", "29 CFR 1910", "21 CFR 117", "21 CFR 101", "29 CFR 516", "40 CFR 82"])
d = rr.diff(part)
st.bar_chart(d["changes_by_year"], x="year", y=["changes", "substantive"], stack=False)
st.info(d["summary"])
