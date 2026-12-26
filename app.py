import streamlit as st
from agent import FinGuardAgent

st.set_page_config(page_title="FinGuard — SQL + Policy RAG Copilot", layout="centered")
st.title("FinGuard — Financial Audit Copilot")
st.caption("Hybrid AI Agent: Safe Read-Only SQLite Queries + Policy RAG with Citations")


@st.cache_resource
def load_agent():
    return FinGuardAgent()


agent = load_agent()

st.markdown("**Try a sample audit query:**")
c1, c2, c3 = st.columns(3)
sample = ""
if c1.button("SQL Only"):
    sample = "Show the top 5 cities by total settled transaction amount."
if c2.button("Policy Only"):
    sample = "What is the penalty for early withdrawal and the SLA for failed settlements?"
if c3.button("Hybrid Audit (Both)"):
    sample = "Find the top 5 premature redemptions by amount and check which ones violate the age-based lock-in policy."

question = st.text_input(
    "Ask a financial ledger or compliance question:",
    value=sample,
    placeholder="e.g., Find failed transactions above INR 500,000 and check the escalation rule",
)

if st.button("Run Audit", type="primary") or sample:
    if not question.strip():
        st.warning("Please enter a question first.")
    else:
        with st.spinner("Routing and auditing..."):
            try:
                out = agent.ask(question)
                st.info(f"**Route Selected:** `{out['route']}`")
                st.markdown("### Audit Answer")
                st.markdown(out["answer"])

                st.markdown("### Verification Traces")
                for t in out["traces"]:
                    with st.expander(f"Inspect {t['tool']}"):
                        if t["tool"] == "SQLQueryTool":
                            st.code(t["trace"], language="sql")
                        else:
                            st.text(t["trace"])
                        st.caption("Raw Tool Output:")
                        st.text(t["output"])
            except Exception as e:
                st.error(f"Temporary API error — please click Run Audit again. ({e})")