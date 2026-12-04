"""RegRadar Streamlit app: login + 6 screens.

Run from the repo root:   streamlit run app/app.py
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # so "import regradar_core" works
import regradar_core as rr  # noqa: E402

st.set_page_config(page_title="RegRadar", page_icon="📡", layout="wide")
st.markdown("""
<style>
[data-testid="stAppDeployButton"] {display: none;}
.block-container {padding-top: 2rem; max-width: 1400px;}
h1 {font-weight: 800 !important; letter-spacing: -0.8px;
    background: linear-gradient(90deg, #FFFFFF 0%, #7FB0FF 100%);
    -webkit-background-clip: text; background-clip: text; color: transparent !important;}
h3 {font-weight: 700 !important; border-left: 4px solid #4F8EF7; padding-left: 12px !important; margin-top: 1.2rem !important;}
[data-testid="stCaptionContainer"] {color: #8A96AD;}
[data-testid="stMetric"] {background: linear-gradient(180deg, #1A2338 0%, #151D2E 100%); border: 1px solid #26314A;
    border-radius: 16px; padding: 18px 22px; box-shadow: 0 4px 14px rgba(0,0,0,.28); transition: transform .15s ease;}
[data-testid="stMetric"]:hover {transform: translateY(-2px); border-color: #3E6FC4;}
[data-testid="stMetricLabel"] p {text-transform: uppercase; letter-spacing: .07em; font-size: .72rem !important; color: #8A96AD !important;}
[data-testid="stMetricValue"] {color: #7FB0FF; font-weight: 800;}
[data-testid="stSidebar"] {background: linear-gradient(180deg, #121A2B 0%, #0D1220 100%); border-right: 1px solid #1F2940;}
[data-testid="stSidebarNav"] a {border-radius: 10px; margin: 2px 6px;}
[data-testid="stSidebarNav"] a[aria-current="page"] {background: #1C2945; box-shadow: inset 3px 0 0 #4F8EF7;}
[data-testid="stSidebar"] [data-testid="stAlert"] {background: #13233A; border: 1px solid #2B4A7A; border-radius: 14px;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius: 16px;}
[data-testid="stDataFrame"], [data-testid="stExpander"] {border-radius: 12px; overflow: hidden;}
[data-testid="stAlert"] {border-radius: 12px;}
.stButton > button, .stFormSubmitButton > button {border-radius: 10px; font-weight: 600; transition: all .15s ease;}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
    background: linear-gradient(90deg, #3E6FC4 0%, #4F8EF7 100%) !important; border: none !important;}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {filter: brightness(1.1);}
[data-testid="stChatMessage"] {background: #151D2E; border: 1px solid #222C43; border-radius: 16px; padding: 8px 14px;}
[data-testid="stChatInput"] {border-radius: 16px; border: 1px solid #2B3A5C;}
.rr-brand {font-size: 1.4rem; font-weight: 800; letter-spacing: -0.3px; margin: 0 0 .1rem 0;}
.rr-tag {color: #8A96AD; font-size: .8rem; margin-bottom: .8rem; line-height: 1.3;}
.rr-hero {text-align: center; padding: 3rem 0 1.2rem 0;}
.rr-logo {font-size: 3.4rem; line-height: 1;}
.rr-hero h1 {font-size: 3rem; margin: .4rem 0 .2rem 0;}
.rr-hero p {color: #A9B4C8; font-size: 1.05rem; margin: 0 auto; max-width: 520px;}
.rr-chips {display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin: 1.2rem 0 .4rem 0;}
.rr-chip {background: #162038; border: 1px solid #26314A; border-radius: 999px; padding: 6px 12px; font-size: .82rem; color: #C9D3E6;}
</style>
""", unsafe_allow_html=True)


# ---------- session defaults ----------
st.session_state.setdefault("user", None)
st.session_state.setdefault("profile", None)
st.session_state.setdefault("neighborhood", "Fenway")


def login_page():
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        st.markdown("""<div class="rr-hero"><div class="rr-logo">📡</div><h1>RegRadar</h1>
<p>Which rules apply to my business, what's changing, and where should I open?</p></div>""",
                    unsafe_allow_html=True)
        with st.form("login"):
            user = st.text_input("Username", placeholder="demo_owner")
            st.text_input("Password or access token", type="password")
            if st.form_submit_button("Sign in", type="primary", width="stretch"):
                st.session_state.user = user or "demo_owner"
                try:  # bring back this user's last saved profile
                    last = rr.latest_profile(st.session_state.user)
                except Exception:  # noqa: BLE001
                    last = None
                if last:
                    st.session_state.business_text = last["business_text"]
                    st.session_state.neighborhood = last["neighborhood"]
                st.rerun()
        st.markdown("""<div class="rr-chips"><span class="rr-chip">📋 Federal + Massachusetts rules</span>
<span class="rr-chip">📅 Upcoming deadlines</span><span class="rr-chip">📍 26 Boston neighborhoods</span>
<span class="rr-chip">💬 Ask in plain English</span></div>""", unsafe_allow_html=True)
        st.caption("Built on Snowflake, dbt, Airflow, LangGraph and a local LLM. Informational only, not legal advice.")


def business_sidebar():
    hoods = rr.neighborhoods()
    with st.sidebar:
        st.markdown('<div class="rr-brand">📡 RegRadar</div><div class="rr-tag">Rules, deadlines and locations for Massachusetts small businesses</div>', unsafe_allow_html=True)
        st.markdown("### Your business")
        with st.form("business_profile"):
            text = st.text_input("What business?", value=st.session_state.get("business_text", "cafe"))
            current = st.session_state.neighborhood
            hood = st.selectbox("Where?", hoods, index=hoods.index(current) if current in hoods else 0)
            submitted = st.form_submit_button("Set profile", type="primary", width="stretch")
        if submitted or st.session_state.profile is None:
            business = text.strip() or "cafe"
            with st.spinner("Matching your business..."):
                st.session_state.profile = {**rr.profile(business), "neighborhoods": [hood]}
            st.session_state.business_text = business
            st.session_state.neighborhood = hood
            st.session_state.pop("industry_choice", None)
            if submitted:
                try:
                    rr.save_profile(st.session_state.user, st.session_state.profile, hood)
                except Exception as e:  # noqa: BLE001
                    st.caption(f"(Profile not saved: {e})")
        p = st.session_state.profile
        cands = p.get("candidates") or []
        if len(cands) > 1:
            labels = [f"{c['naics_code']} · {c['naics_title']}" for c in cands]
            choice = st.radio("Closest industries (pick the one that fits):", labels, key="industry_choice")
            c = cands[labels.index(choice)]
            if c["naics_code"] != p["naics_code"]:
                p = {**p, "naics_code": c["naics_code"], "naics_title": c["naics_title"],
                     "confidence": c["confidence"]}
                st.session_state.profile = p
        st.info(f"{p['business_text'].title()} · {st.session_state.neighborhood}\n\n"
                   f"NAICS {p['naics_code']} · {p['naics_title']}")
        if (p.get("confidence") or 0) < 0.6:
            st.warning("Weak industry match. If none of the options fit, describe the business "
                       "with more common words (e.g. 'tea cafe' instead of 'matcha shop').")
        st.caption(f"Signed in as {st.session_state.user}")


if st.session_state.user is None:
    st.navigation([st.Page(login_page, title="Sign in")]).run()
else:
    business_sidebar()
    views = Path(__file__).parent / "views"
    pages = [st.Page(views / "dashboard.py", title="Dashboard", icon="📊", default=True),
             st.Page(views / "ask.py", title="Ask RegRadar", icon="💬"),
             st.Page(views / "my_rules.py", title="My Rules", icon="📋"),
             st.Page(views / "rule_diff.py", title="Rule-Diff Timeline", icon="🕒"),
             st.Page(views / "location.py", title="Location Advisor", icon="📍"),
             st.Page(views / "brief.py", title="Compliance Brief", icon="📄")]
    st.navigation(pages).run()
