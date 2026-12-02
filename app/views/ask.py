import streamlit as st
import regradar_core as rr

st.title("Ask RegRadar")
st.caption("Ask in plain English. Every answer shows the route, the SQL and the sources.")
st.session_state.setdefault("chat", [])
for turn in st.session_state.chat:
    with st.chat_message("user"):
        st.write(turn["q"])
    with st.chat_message("assistant"):
        r = turn["r"]
        st.write(r["answer"])
        st.caption(f"Route: {r['route']} · Sources: {', '.join(r['sources'])} · {r['latency_s']} s"
                   + ("" if r["confident"] else " · ⚠ not confident"))
        if r.get("sql"):
            with st.expander("SQL and result"):
                st.code(r["sql"], language="sql")
                st.dataframe(r["rows"], hide_index=True)
q = st.chat_input("Ask about rules, deadlines, bills or neighborhoods…")
if q:
    st.session_state.chat.append({"q": q, "r": rr.ask(q, st.session_state.profile)})
    st.rerun()
