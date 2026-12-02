import streamlit as st
import regradar_core as rr

p = st.session_state.profile
st.title("Location Advisor")
st.caption("Residents, students, transit and competition (Census, College Scorecard, MBTA, city licenses)")
hoods = st.multiselect("Compare", ["Fenway", "Jamaica Plain", "Back Bay", "Downtown", "South End"],
                       default=[st.session_state.neighborhood, "Jamaica Plain"])
if hoods:
    rows = rr.location(p["business_text"], hoods)
    st.dataframe(rows, use_container_width=True, hide_index=True)
    c1, c2 = st.columns(2)
    c1.bar_chart(rows, x="neighborhood", y="competitors")
    c2.bar_chart(rows, x="neighborhood", y="people_per_competitor")
