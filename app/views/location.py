import streamlit as st
import regradar_core as rr

p, hood = st.session_state.profile, st.session_state.neighborhood
is_food = str(p["naics_code"])[:3] in ("311", "312", "445", "722")
unit = "competitor" if is_food else "food business"
st.title("Location Advisor")
st.caption("Compare Boston neighborhoods on residents, students, transit and food businesses "
           "(Census ACS, College Scorecard, MBTA, Boston food licenses)")

hoods = st.multiselect("Compare neighborhoods", rr.neighborhoods(),
                       default=list(dict.fromkeys([hood, "Jamaica Plain", "Fenway"])))
rows = rr.location(p["business_text"], hoods) if hoods else []
tiny = [r["neighborhood"] for r in rows if r["residents"] < 1000]
rows = sorted([r for r in rows if r["residents"] >= 1000 and r["people_per_competitor"]],
              key=lambda r: r["people_per_competitor"], reverse=True)
if tiny:
    st.caption(f"Too few residents to compare: {', '.join(tiny)}")

if rows:
    best = rows[0]
    st.success(f"**Least competition among these: {best['neighborhood']}**, with {best['people_per_competitor']} "
               f"people per {unit}, {best['residents']:,} residents and {best['stations']} transit stations.")
    cards = st.columns(min(len(rows), 4))
    for col, r in zip(cards, rows[:4]):
        col.metric(r["neighborhood"], f"{r['people_per_competitor']} / {unit}",
                   help=f"{r['residents']:,} residents ÷ {r['competitors']} food businesses")

    st.subheader("Side by side")
    st.dataframe(rows, width="stretch", hide_index=True,
                 column_order=["neighborhood", "residents", "students", "stations", "competitors",
                               "people_per_competitor", "median_income"],
                 column_config={
                     "neighborhood": "Neighborhood",
                     "residents": st.column_config.NumberColumn("Residents", format="localized"),
                     "students": st.column_config.NumberColumn("Students nearby", format="localized"),
                     "stations": "Transit stations",
                     "competitors": "Competitors" if is_food else "Food businesses",
                     "people_per_competitor": st.column_config.NumberColumn(f"People per {unit}", format="localized"),
                     "median_income": st.column_config.NumberColumn("Median income", format="dollar"),
                 })

    c1, c2 = st.columns(2)
    with c1:
        st.subheader(f"People per {unit}")
        st.caption("Higher means less competition")
        st.bar_chart(rows, x="neighborhood", y="people_per_competitor", horizontal=True,
                     color="#4F8EF7", x_label="", y_label="")
    with c2:
        st.subheader("Residents")
        st.caption("Potential local customers")
        st.bar_chart(rows, x="neighborhood", y="residents", horizontal=True,
                     color="#7FB0FF", x_label="", y_label="")
    if not is_food:
        st.caption("Business counts come from Boston food licenses, so for a non-food business they show how busy an area is.")
else:
    st.info("Pick at least one neighborhood with residents to compare.")
