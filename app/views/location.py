import streamlit as st
import regradar_core as rr

p, hood = st.session_state.profile, st.session_state.neighborhood
UNIT = {"food": ("competitor", "competitors"), "retail": ("retail business", "retail businesses"),
        "construction": ("construction business", "construction businesses"), "food_proxy": ("food business", "food businesses")}
SRC = {"food": "Boston food licenses", "retail": "Census business counts by ZIP",
       "construction": "Census business counts by ZIP", "food_proxy": "Boston food licenses"}
st.title("Location Advisor")
st.caption("Compare Boston neighborhoods on residents, students, transit and competition "
           "(Census ACS, College Scorecard, MBTA, Boston food licenses, Census business counts)")

hoods = st.multiselect("Compare neighborhoods", rr.neighborhoods(),
                       default=list(dict.fromkeys([hood, "Jamaica Plain", "Fenway"])))
rows = rr.location(p["business_text"], hoods, p["naics_code"]) if hoods else []
kind = rows[0]["competitor_kind"] if rows else rr.competitor_kind(p["naics_code"])
one, many = UNIT[kind]
tiny = [r["neighborhood"] for r in rows if r["residents"] < 1000]
rows = [r for r in rows if r["residents"] >= 1000]
ranked = sorted([r for r in rows if r["people_per_competitor"]], key=lambda r: r["people_per_competitor"], reverse=True)
if tiny:
    st.caption(f"Too few residents to compare: {', '.join(tiny)}")

if rows:
    if kind != "food_proxy" and ranked:
        best = ranked[0]
        st.success(f"**Least competition among these: {best['neighborhood']}**, with {best['people_per_competitor']:,} "
                   f"people per {one}, {best['residents']:,} residents and {best['stations']} transit stations.")
    else:
        big = max(rows, key=lambda r: r["residents"])
        st.info(f"**Largest customer base among these: {big['neighborhood']}**, with {big['residents']:,} residents and "
                f"{big['stations']} transit stations. We don't have competitor data for this industry yet.")
    order = ranked + [r for r in rows if r not in ranked]
    if kind == "food_proxy":  # no competitor data for this industry: area facts only for this view
        for col, r in zip(st.columns(min(len(rows), 4)), rows[:4]):
            col.metric(f"{r['neighborhood']} · residents", f"{r['residents']:,}",
                       help=f"{r['stations']} transit stations, median income ${(r['median_income'] or 0):,.0f}")
        st.subheader("Side by side")
        st.dataframe(rows, width="stretch", hide_index=True,
                     column_order=["neighborhood", "residents", "students", "stations", "median_income"],
                     column_config={"neighborhood": "Neighborhood",
                                    "residents": st.column_config.NumberColumn("Residents", format="localized"),
                                    "students": st.column_config.NumberColumn("Students nearby", format="localized"),
                                    "stations": "Transit stations",
                                    "median_income": st.column_config.NumberColumn("Median income", format="dollar")})
        st.bar_chart(rows, x="neighborhood", y="residents", horizontal=True, color="#7FB0FF", x_label="", y_label="")
        st.caption("Competitor counts exist for food, retail and construction businesses; for this industry we show area facts only.")
        st.stop()
    for col, r in zip(st.columns(min(len(order), 4)), order[:4]):
        ppc = r["people_per_competitor"]
        col.metric(f"{r['neighborhood']} · people per {one}", f"{ppc:,}" if ppc else "no data",
                   help=f"{r['residents']:,} residents ÷ {r['competitors']} {many}" if ppc else "No business count for this area")

    st.subheader("Side by side")
    st.dataframe(order, width="stretch", hide_index=True,
                 column_order=["neighborhood", "residents", "students", "stations", "competitors",
                               "people_per_competitor", "median_income"],
                 column_config={
                     "neighborhood": "Neighborhood",
                     "residents": st.column_config.NumberColumn("Residents", format="localized"),
                     "students": st.column_config.NumberColumn("Students nearby", format="localized"),
                     "stations": "Transit stations",
                     "competitors": many.capitalize(),
                     "people_per_competitor": st.column_config.NumberColumn(f"People per {one}", format="localized"),
                     "median_income": st.column_config.NumberColumn("Median income", format="dollar"),
                 })

    c1, c2 = st.columns(2)
    with c1:
        st.subheader(f"People per {one}")
        st.caption("Higher means less competition")
        if ranked:
            st.bar_chart(ranked, x="neighborhood", y="people_per_competitor", horizontal=True,
                         color="#4F8EF7", x_label="", y_label="")
    with c2:
        st.subheader("Residents")
        st.caption("Potential local customers")
        st.bar_chart(order, x="neighborhood", y="residents", horizontal=True, color="#7FB0FF", x_label="", y_label="")
    note = f"Business counts: {SRC[kind]}."
    if kind in ("retail", "construction"):
        note += " Each ZIP code is mapped to its main neighborhood, so counts are approximate."
    if kind == "food_proxy":
        note += " For this industry they show how busy an area is, not your direct competitors."
    st.caption(note)
else:
    st.info("Pick at least one neighborhood with residents to compare.")
