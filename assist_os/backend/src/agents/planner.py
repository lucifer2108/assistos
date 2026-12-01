"""
ASSIST OS — Planner Agent (v2.0)
Decomposes high-level goals into structured subtask sequences using LLM reasoning.
"""
import json
import re
from src.agents.llm_router import llm_chat, LLMProvider

PLANNER_SYSTEM = """You are ASSIST OS Planner — an expert task decomposition engine.
When given a goal, respond ONLY with a valid JSON array of subtasks.
Each subtask must have: id (int), description (str), depends_on (list of ints), status ("pending").
No preamble, no explanation, only the JSON array.
Example:
[
  {"id": 1, "description": "Research the topic", "depends_on": [], "status": "pending"},
  {"id": 2, "description": "Summarize findings", "depends_on": [1], "status": "pending"}
]"""


class PlannerAgent:
    def __init__(self, provider: str = LLMProvider.OLLAMA):
        self.provider = provider

    async def decompose(self, goal: str) -> list[dict]:
        """Decomposes a goal into an ordered subtask list via LLM."""
        prompt = f"Decompose this goal into clear subtasks:\n\nGOAL: {goal}"

        try:
            raw = await llm_chat(prompt, system=PLANNER_SYSTEM, provider=self.provider)

            # Extract JSON array robustly
            match = re.search(r"\[.*\]", raw, re.DOTALL)
            if match:
                return json.loads(match.group())
        except Exception:
            pass

        # Fallback: return structured scaffold if LLM fails
        return [
            {"id": 1, "description": f"Analyze: {goal}", "depends_on": [], "status": "pending"},
            {"id": 2, "description": "Gather resources", "depends_on": [1], "status": "pending"},
            {"id": 3, "description": "Execute task", "depends_on": [2], "status": "pending"},
            {"id": 4, "description": "Validate results", "depends_on": [3], "status": "pending"},
        ]

    async def summarize(self, results: list[str]) -> str:
        """Summarizes completed subtask results into a final report."""
        combined = "\n".join(f"- {r}" for r in results)
        prompt = f"Summarize these completed task results into a concise report:\n\n{combined}"
        return await llm_chat(prompt, provider=self.provider)
