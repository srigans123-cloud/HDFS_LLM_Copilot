import re
import streamlit as st
import duckdb
import ollama

st.set_page_config(page_title="HDFS LLM Copilot", page_icon="🤖", layout="wide")

DB_PATH = "hdfs.duckdb"
MODEL = "qwen2.5:7b"

SCHEMA = """
blocks(block_id VARCHAR, n_lines BIGINT, anomaly_score DOUBLE, is_anomaly BOOLEAN);
logs(ts TIMESTAMP, level VARCHAR, component VARCHAR, template_id BIGINT, block_id VARCHAR);
templates(template_id BIGINT, template VARCHAR, n_lines BIGINT);
block_events(block_id VARCHAR, template_id BIGINT, n BIGINT);
"""

st.title("🤖 HDFS LLM Copilot")
st.caption("Talking to 11M Logs | Qwen 2.5 7B + DuckDB")

with st.sidebar:
    st.header("System Status")
    st.success("Local LLM: Qwen 2.5 7B")
    st.success("Database: DuckDB")
    st.success("Mode: Read-only")
    st.metric("HDFS log records", "11,175,629")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("sql"):
            with st.expander("Generated SQL"):
                st.code(message["sql"], language="sql")
        if message.get("records") is not None:
            st.table(message["records"])

def validate_sql(sql):
    sql = re.sub(r"```(?:sql)?", "", sql, flags=re.IGNORECASE)
    sql = sql.replace("```", "").strip().rstrip(";")

    if not re.match(r"^SELECT\b", sql, re.IGNORECASE):
        raise ValueError("Only SELECT queries are allowed.")

    if ";" in sql:
        raise ValueError("Multiple SQL statements are not allowed.")

    forbidden = r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|COPY|ATTACH|DETACH|EXPORT|IMPORT|PRAGMA|INSTALL|LOAD|CALL|SET|VACUUM)\b"
    if re.search(forbidden, sql, re.IGNORECASE):
        raise ValueError("Unsafe SQL operation detected.")

    if not re.search(r"\bLIMIT\b", sql, re.IGNORECASE):
        sql += " LIMIT 100"

    return sql

question = st.chat_input("Ask anything about your HDFS logs...")

if question:
    st.session_state.messages.append({"role": "user", "content": question})

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Qwen is generating SQL..."):
                response = ollama.chat(
                    model=MODEL,
                    messages=[
                        {
                            "role": "system",
                            "content": f"""
You are an expert DuckDB SQL analyst.
Database schema:
{SCHEMA}
Generate only DuckDB SELECT statements.
Use only the supplied tables and columns.
Return SQL only, without markdown.
"""
                        },
                        {"role": "user", "content": question}
                    ]
                )

                safe_sql = validate_sql(response["message"]["content"])

            with st.expander("Generated SQL", expanded=True):
                st.code(safe_sql, language="sql")

            with st.spinner("Querying HDFS logs..."):
                con = duckdb.connect(DB_PATH, read_only=True)
                try:
                    cursor = con.execute(safe_sql)
                    columns = [d[0] for d in cursor.description]
                    rows = cursor.fetchmany(100)
                finally:
                    con.close()

            records = [dict(zip(columns, row)) for row in rows]

            if records:
                st.subheader("Query Results")
                st.table(records)
            else:
                st.info("No matching records found.")

            with st.spinner("Explaining results..."):
                explanation = ollama.chat(
                    model=MODEL,
                    messages=[
                        {
                            "role": "system",
                            "content": "Explain the supplied SQL results clearly. Do not invent statistics."
                        },
                        {
                            "role": "user",
                            "content": f"Question: {question}\nResults: {records[:30]}"
                        }
                    ]
                )

            answer = explanation["message"]["content"]
            st.subheader("Analysis")
            st.markdown(answer)

            st.session_state.messages.append({
                "role": "assistant",
                "content": answer,
                "sql": safe_sql,
                "records": records
            })

        except Exception as e:
            st.error(f"Error: {e}")

st.divider()
st.caption("HDFS LLM Copilot | Local AI | DuckDB")
