# FinGuard — Agentic SQL + Policy RAG Audit Copilot

A lightweight Python AI agent that audits a synthetic financial bond ledger (`SQLite`) against compliance policies (`policy_rules.txt`) with full SQL and citation traceability.

## Architecture
- `setup_data.py`: Generates a reproducible synthetic SQLite ledger (`50` accounts, `300` transactions, composite B-Tree index) and numbered compliance rules (`[RULE-1]`–`[RULE-5]`).
- `tools.py`: Defines `BaseTool(ABC)` (Strategy Pattern) with two tools:
  - `SQLQueryTool`: Dynamic schema + `SELECT DISTINCT` enum injection, read-only SQL guardrail (`SELECT`/`WITH` only, blocks `DROP`/`DELETE`/`UPDATE`/`;`), and 1-step SQLite error self-correction.
  - `PolicyRAGTool`: Rule-based chunking, `gemini-embedding-001` embeddings (`RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`), and NumPy unit-vector cosine similarity.
- `agent.py`: Few-shot router (`SQL`, `POLICY`, or `BOTH`) using **Policy-First Chaining** so `SQLQueryTool` reads relevant rules before generating compliance SQL.
- `app.py`: Streamlit UI with `@st.cache_resource` embedding cache and expandable SQL + citation traces.

## Run Locally
```bash
pip install -r requirements.txt
# Add GEMINI_API_KEY=... to .env
python setup_data.py
streamlit run app.py