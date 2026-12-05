import streamlit as st
import regradar_core as rr

p, hood = st.session_state.profile, st.session_state.neighborhood
kind = rr.competitor_kind(p["naics_code"])
UNIT = {"food": ("competitor", "Competitors"), "retail": ("retail business", "Retail businesses"),
        "construction": ("construction business", "Construction businesses"), "food_proxy": ("food business", "Food businesses")}
one, many = UNIT[kind]
st.title("Compliance Brief")
b = rr.brief(p, hood)
st.write(b["summary"])
st.subheader("Rules that apply")
if b["obligations"]:
    st.dataframe(b["obligations"], width="stretch", hide_index=True, column_order=["citation", "title", "level", "agency"])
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
hoods = [r["neighborhood"] for r in (b.get("location") or [])] or [hood]
loc = rr.location(p["business_text"], hoods, p["naics_code"])
cols = ["neighborhood", "residents", "students", "stations", "median_income"]
if kind != "food_proxy":
    cols[4:4] = ["competitors", "people_per_competitor"]
st.dataframe(loc, width="stretch", hide_index=True, column_order=cols,
             column_config={"neighborhood": "Neighborhood",
                            "residents": st.column_config.NumberColumn("Residents", format="localized"),
                            "students": st.column_config.NumberColumn("Students nearby", format="localized"),
                            "stations": "Transit stations", "competitors": many,
                            "people_per_competitor": st.column_config.NumberColumn(f"People per {one}", format="localized"),
                            "median_income": st.column_config.NumberColumn("Median income", format="dollar")})
if kind == "food_proxy":
    st.caption("Competitor counts exist for food, retail and construction businesses; for this industry we show area facts only.")
