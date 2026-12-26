import os
import re
import sqlite3
from abc import ABC, abstractmethod
from dotenv import load_dotenv
from google import genai
import numpy as np

load_dotenv()  # loads GEMINI_API_KEY from .env into environment
client = genai.Client()  # automatically reads GEMINI_API_KEY
MODEL = "gemini-3.5-flash-lite"
EMBED_MODEL = "gemini-embedding-001"


class BaseTool(ABC):
    @abstractmethod
    def run(self, question):
        """Every tool takes a question and returns {'tool', 'output', 'trace'}."""
        pass


class SQLQueryTool(BaseTool):
    FORBIDDEN = ("DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "ATTACH", "PRAGMA")

    def __init__(self, db_path="bonds_ledger.db"):
        self.db_path = db_path
        self.schema = self._get_schema()

    def _get_schema(self):
        conn = sqlite3.connect(self.db_path)
        rows = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND sql IS NOT NULL"
        ).fetchall()
        schema = "\n".join(r[0] for r in rows)

        # Inject distinct enum values so the LLM never guesses wrong string literals
        for table, col in [("transactions", "txn_type"), ("transactions", "status"),
                           ("transactions", "bond_type"), ("accounts", "account_tier")]:
            vals = [r[0] for r in conn.execute(f"SELECT DISTINCT {col} FROM {table}").fetchall()]
            schema += f"\n-- {table}.{col} values: {vals}"

        conn.close()
        return schema

    def _is_safe_sql(self, sql):
        cleaned = sql.strip().rstrip(";")
        upper = cleaned.upper()
        if not (upper.startswith("SELECT") or upper.startswith("WITH")):
            return False, "Blocked: only SELECT/WITH read-only queries are allowed."
        if ";" in cleaned:
            return False, "Blocked: multiple SQL statements are not allowed."
        for kw in self.FORBIDDEN:
            if re.search(rf"\b{kw}\b", upper):
                return False, f"Blocked dangerous keyword: {kw}"
        return True, cleaned

    def _generate_sql(self, question, error_feedback=None, policy_context=None):
        prompt = f"""You are a SQLite expert. Convert the question to ONE read-only SQLite SELECT query.
Return ONLY raw SQL (no markdown, no explanation).

Schema:
{self.schema}

Examples:
Q: How many HNI accounts are in Mumbai?
SQL: SELECT COUNT(*) AS hni_mumbai FROM accounts WHERE account_tier = 'HNI' AND city = 'Mumbai'

Q: Top 3 accounts by total settled amount?
SQL: SELECT a.holder_name, SUM(t.amount_inr) AS total_amt FROM accounts a JOIN transactions t ON a.account_id = t.account_id WHERE t.status = 'SETTLED' GROUP BY a.account_id ORDER BY total_amt DESC LIMIT 3

Question: {question}
"""
        if policy_context:
            prompt += f"\nRelevant Policy Rules (select ALL columns needed to verify these rules):\n{policy_context}\n"
        if error_feedback:
            prompt += f"\nPrevious SQL failed with error: {error_feedback}\nFix the SQL and return ONLY raw SQL."

        resp = client.models.generate_content(
            model=MODEL, contents=prompt, config={"temperature": 0.0}
        )
        sql = resp.text.strip()
        sql = re.sub(r"^```(?:sql)?\s*|\s*```$", "", sql, flags=re.IGNORECASE).strip()
        return sql

    def _execute(self, sql):
        conn = sqlite3.connect(self.db_path)
        cur = conn.execute(sql)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()[:20]  # cap output rows for clean prompt context
        conn.close()
        return cols, rows

    def run(self, question, policy_context=None):
        sql = self._generate_sql(question, policy_context=policy_context)
        for attempt in range(2):
            ok, msg = self._is_safe_sql(sql)
            if not ok:
                return {"tool": "SQLQueryTool", "output": msg, "trace": sql}
            try:
                cols, rows = self._execute(msg)
                return {
                    "tool": "SQLQueryTool",
                    "output": f"Columns: {cols}\nRows ({len(rows)} shown): {rows}",
                    "trace": msg,
                }
            except sqlite3.Error as e:
                if attempt == 0:
                    sql = self._generate_sql(
                        question, error_feedback=str(e), policy_context=policy_context
                    )
                else:
                    return {"tool": "SQLQueryTool", "output": f"SQL Error: {e}", "trace": sql}
class PolicyRAGTool(BaseTool):
    def __init__(self, policy_path="policy_rules.txt"):
        with open(policy_path, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        # Split into clean rule chunks (one chunk per [RULE-X] block)
        self.chunks = [c.strip() for c in raw.split("\n\n") if c.strip()]
        self.vectors = self._embed(self.chunks, task_type="RETRIEVAL_DOCUMENT")

    def _embed(self, texts, task_type):
        resp = client.models.embed_content(
            model=EMBED_MODEL,
            contents=texts,
            config={"task_type": task_type},
        )
        mat = np.array([e.values for e in resp.embeddings], dtype=np.float32)
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        return mat / np.clip(norms, 1e-10, None)  # unit vectors for cosine similarity

    def run(self, question, top_k=2):
        q_vec = self._embed([question], task_type="RETRIEVAL_QUERY")[0]
        scores = self.vectors @ q_vec  # dot product of unit vectors = cosine similarity
        top_idx = np.argsort(scores)[::-1][:top_k]

        hits = []
        trace = []
        for idx in top_idx:
            score = round(float(scores[idx]), 3)
            hits.append(self.chunks[idx])
            trace.append(f"Score {score} | {self.chunks[idx].splitlines()[0]}")

        return {
            "tool": "PolicyRAGTool",
            "output": "\n\n".join(hits),
            "trace": "\n".join(trace),
        }

if __name__ == "__main__":
    rag = PolicyRAGTool()
    res = rag.run("What is the fee for early withdrawal by a 65 year old?")
    print("MATCHES:\n", res["trace"])
    print("\nCHUNKS:\n", res["output"])