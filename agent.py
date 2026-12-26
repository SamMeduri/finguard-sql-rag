from tools import client, MODEL, SQLQueryTool, PolicyRAGTool


class FinGuardAgent:
    def __init__(self):
        # Composition (HAS-A) + Strategy Pattern: swap or add tools cleanly
        self.tools = {
            "SQL": SQLQueryTool(),
            "POLICY": PolicyRAGTool(),
        }

    def _decide_tools(self, question):
        prompt = f"""Classify which data source(s) are needed to answer the question.
Reply with ONLY ONE word: SQL, POLICY, or BOTH.

Examples:
Q: How many failed transactions happened in Mumbai? -> SQL
Q: What is the penalty for premature redemption? -> POLICY
Q: Find top 5 premature redemptions and check which ones violate the lock-in rule. -> BOTH

Question: {question}
Answer:"""
        resp = client.models.generate_content(
            model=MODEL, contents=prompt, config={"temperature": 0.0}
        )
        route = resp.text.strip().upper()
        if "BOTH" in route:
            return ["SQL", "POLICY"]
        if "POLICY" in route:
            return ["POLICY"]
        return ["SQL"]

    def _synthesize(self, question, tool_results):
        context = "\n\n".join(
            f"--- {r['tool']} ---\n{r['output']}" for r in tool_results
        )
        prompt = f"""You are FinGuard, a strict financial compliance assistant.
Answer the user's question using ONLY the tool outputs below.
- Cite exact [RULE-X] tags whenever referencing a policy.
- Cite exact holder names, ages, amounts, and holding years from SQL outputs.
- If the provided context is not enough to answer, say "Not enough data in records."

Tool Outputs:
{context}

User Question: {question}
"""
        resp = client.models.generate_content(
            model=MODEL, contents=prompt, config={"temperature": 0.1}
        )
        return resp.text.strip()

    def ask(self, question):
        chosen = self._decide_tools(question)
        results = []
        policy_text = None

        if "POLICY" in chosen:
            policy_res = self.tools["POLICY"].run(question)
            results.append(policy_res)
            policy_text = policy_res["output"]

        if "SQL" in chosen:
            sql_res = self.tools["SQL"].run(question, policy_context=policy_text)
            results.append(sql_res)

        answer = self._synthesize(question, results)
        return {
            "route": " + ".join(chosen),
            "answer": answer,
            "traces": results,
        }


if __name__ == "__main__":
    agent = FinGuardAgent()
    q = "Find the top 5 premature redemptions by amount and check which ones violate the age-based lock-in policy."
    out = agent.ask(q)
    print("ROUTE:", out["route"])
    print("\nFINAL ANSWER:\n", out["answer"])
    print("\nTRACES:")
    for t in out["traces"]:
        print(f"[{t['tool']}]\n{t['trace']}\n")