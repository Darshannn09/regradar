"""RegRadar Streamlit app: login + 6 screens.

Run from the repo root:   streamlit run app/app.py
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # so "import regradar_core" works
import regradar_core as rr  # noqa: E402

st.set_page_config(page_title="RegRadar", page_icon="📡", layout="wide")

# ---------- session defaults ----------
st.session_state.setdefault("user", None)
st.session_state.setdefault("profile", None)
st.session_state.setdefault("neighborhood", "Fenway")


def login_page():
    st.title("RegRadar")
    st.caption("Regulation and location intelligence for Massachusetts small businesses")
    with st.form("login"):
        user = st.text_input("Snowflake username", placeholder="demo_owner")
        st.text_input("Password or access token", type="password")
        if st.form_submit_button("Sign in", type="primary"):
            # Day 1: accept any name. Day 2: connect to Snowflake as this user so RBAC and masking apply.
            st.session_state.user = user or "demo_owner"
            try:  # bring back this user's last saved profile
                last = rr.latest_profile(st.session_state.user)
            except Exception:  # noqa: BLE001
                last = None
            if last:
                st.session_state.business_text = last["business_text"]
                st.session_state.neighborhood = last["neighborhood"]
            st.rerun()


def business_sidebar():
    hoods = rr.neighborhoods()
    with st.sidebar:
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
        st.success(f"{p['business_text'].title()} · {st.session_state.neighborhood}\n\n"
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
