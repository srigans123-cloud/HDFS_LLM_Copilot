import streamlit as st
import duckdb
import pandas as pd

st.set_page_config(page_title="Log Anomaly Copilot", page_icon="🤖", layout="wide")
st.title("Talking to 11M Logs – LLM Copilot")

# Connect to real database
con = duckdb.connect("hdfs.duckdb", read_only=True)

st.info("Demo mode (no OpenAI key needed). Try the example questions below or type your own.")

# Example questions that work well
examples = [
    "Show the top 10 most anomalous blocks",
    "How many anomalous blocks are there?",
    "Show blocks with anomaly score higher than 0.8",
    "What is the average anomaly score?",
    "Show the 5 blocks with the highest number of lines"
]

st.write("**Try these questions:**")
for q in examples:
    if st.button(q):
        st.session_state["question"] = q

question = st.chat_input("Ask something about the logs...")

if "question" in st.session_state:
    question = st.session_state.pop("question")

if question:
    with st.chat_message("user"):
        st.write(question)

    with st.chat_message("assistant"):
        q = question.lower()

        # Simple rule-based SQL generation for demo
        if "top 10" in q or "most anomalous" in q:
            sql = "SELECT block_id, anomaly_score, n_lines FROM blocks ORDER BY anomaly_score DESC LIMIT 10"
        elif "how many anomalous" in q or "number of anomalous" in q:
            sql = "SELECT COUNT(*) AS anomalous_blocks FROM blocks WHERE is_anomaly = true"
        elif "higher than 0.8" in q or "score > 0.8" in q:
            sql = "SELECT block_id, anomaly_score, n_lines FROM blocks WHERE anomaly_score > 0.8 ORDER BY anomaly_score DESC"
        elif "average anomaly" in q:
            sql = "SELECT AVG(anomaly_score) AS average_anomaly_score FROM blocks"
        elif "highest number of lines" in q:
            sql = "SELECT block_id, n_lines, anomaly_score FROM blocks ORDER BY n_lines DESC LIMIT 5"
        else:
            sql = "SELECT block_id, anomaly_score, n_lines, is_anomaly FROM blocks ORDER BY anomaly_score DESC LIMIT 10"

        st.code(sql, language="sql")

        try:
            df = con.execute(sql).df()
            st.dataframe(df)
            st.success(f"Returned {len(df)} rows from the real database.")
        except Exception as e:
            st.error(f"Error: {e}")
