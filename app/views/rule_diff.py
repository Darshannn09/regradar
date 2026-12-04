import streamlit as st
import regradar_core as rr

p = st.session_state.profile
st.title("Rule-Diff Timeline")
st.caption("How often a regulation changes, and how many changes were substantive (eCFR version history)")
parts = rr.cfr_parts(p["naics_code"])
if not parts:
    st.info("No regulation change history is loaded yet.")
    st.stop()
if not parts[0]["relevant"]:
    st.caption("None of your matched rules point to a tracked regulation, so these are the most-changed ones we track.")
labels = {}
for x in parts:
    linked = f" · {x['linked_rules']} of your rules" if x["linked_rules"] else ""
    labels[f"{x['citation']} · {x['part_name']}{linked}"] = x["citation"]
choice = st.selectbox("Regulation", list(labels))
d = rr.diff(labels[choice])
if d["timeline"]:
    show_baseline = st.toggle("Include first tracked year (baseline snapshot)", value=False)
    data = d["timeline"] if show_baseline or len(d["timeline"]) < 2 else d["timeline"][1:]
    st.bar_chart(data, x="year", y=["changes", "substantive"], stack=False)
    st.info(d["summary"])
else:
    st.info("No recorded changes for this regulation.")
st.subheader("Most recent changes")
if d["recent"]:
    st.dataframe(d["recent"], width="stretch", hide_index=True,
                 column_order=["date", "section", "substantive", "removed"])
else:
    st.info("No individual changes recorded.")
