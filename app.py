"""PlanningPal web app.  Run with:  streamlit run app.py"""
import pandas as pd
import streamlit as st

import ask
import db

st.set_page_config(page_title="PlanningPal", page_icon="🏠", layout="wide")
con = db.connect()

st.title("PlanningPal")
st.caption("Ask plain-English questions about Irish planning applications. "
           "The AI turns your question into filters, the database does the counting, "
           "and the AI explains the result with real application numbers.")

total = con.execute("SELECT count(*) FROM applications").fetchone()[0]
councils = db.authorities(con)
st.sidebar.metric("Applications loaded", f"{total:,}")
st.sidebar.write("**Councils:** " + ", ".join(councils))
st.sidebar.write(f"**AI:** {ask.LLM}")
st.sidebar.caption("Data: National Planning Applications, Department of Housing, Local Government "
                   "and Heritage, via data.gov.ie (CC BY 4.0). Applicant names are never collected.")

tab_ask, tab_explore = st.tabs(["Ask a question", "Explore the numbers"])

# ---------------- Tab 1: ask the AI ----------------
with tab_ask:
    examples = ["Which Galway council refuses more apartment applications?",
                "How many solar farm applications were there since 2024?",
                "How has the number of refusals changed by year?"]
    picked = st.selectbox("Try an example, or type your own below:", [""] + examples)
    question = st.text_input("Your question", value=picked, max_chars=300)

    if st.button("Ask", type="primary") and question.strip():
        with st.spinner("Thinking..."):
            try:
                filters, results, reply = ask.ask(question, con=con)
            except Exception as err:  # network problems, rate limits, model not installed...
                st.error(f"The AI step failed: {err}")
                st.stop()

        st.subheader("Answer")
        st.markdown(reply)

        with st.expander("How the AI read your question (the filters it chose)"):
            st.json(filters)

        stats = pd.DataFrame(results["stats"])
        if not stats.empty:
            st.subheader(f"Breakdown by {filters['group_by']}")
            rate = pd.to_numeric(stats["grant_rate"], errors="coerce") * 100
            stats["grant rate"] = rate.round(0).astype("Int64").astype(str).str.replace("<NA>", "-") + "%"
            st.dataframe(stats.drop(columns=["grant_rate"]), hide_index=True, width="stretch")
            st.bar_chart(stats.set_index("key")[["granted", "refused", "pending"]])

        # Same filters again, this time fetching up to 500 rows with map coordinates.
        f = {k: filters.get(k) for k in ("text", "decision", "received_from", "received_to")}
        _, rows = db.search(con, authority=filters["authorities"] or None, limit=500, **f)
        apps = pd.DataFrame([dict(r) for r in rows])
        st.subheader(f"Matching applications ({results['total_matches']:,})")
        if not apps.empty:
            on_map = apps.dropna(subset=["lat", "lon"])
            if not on_map.empty:
                st.map(on_map, latitude="lat", longitude="lon", size=40)
            st.dataframe(
                apps[["authority", "app_number", "received", "decision", "description", "address", "link"]],
                hide_index=True, width="stretch",
                column_config={"link": st.column_config.LinkColumn("council file")},
            )

# ---------------- Tab 2: plain numbers, no AI needed ----------------
with tab_explore:
    st.write("These charts come straight from the database: no AI involved.")
    keyword = st.text_input("Only applications mentioning (optional):", placeholder="e.g. apartments")
    left, right = st.columns(2)
    with left:
        st.subheader("Grant rate by council")
        by_council = pd.DataFrame(db.stats(con, "authority", text=keyword or None))
        if not by_council.empty:
            st.bar_chart(by_council.set_index("key")["grant_rate"])
            st.dataframe(by_council, hide_index=True, width="stretch")
    with right:
        st.subheader("Applications per year")
        by_year = pd.DataFrame(db.stats(con, "year", text=keyword or None))
        if not by_year.empty:
            st.line_chart(by_year.set_index("key")[["granted", "refused", "pending"]])
            st.dataframe(by_year, hide_index=True, width="stretch")