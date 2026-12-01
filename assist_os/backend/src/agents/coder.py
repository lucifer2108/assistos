"""
ASSIST OS — Coder Agent (v2.0)
Autonomous code generation with iterative self-refinement loop.
Uses Groq for speed when available, falls back to Ollama.
"""
from src.agents.llm_router import llm_chat, LLMProvider

CODER_SYSTEM = """You are ASSIST OS Coder — an expert software engineer.
When asked to write code:
1. Write clean, well-commented, production-ready code.
2. Respond with ONLY the code block — no explanations unless asked.
3. Include a brief docstring at the top of every function.
4. Handle edge cases and exceptions.
"""

REFINE_SYSTEM = """You are ASSIST OS Code Reviewer.
Given code and an error or feedback, return ONLY the corrected code.
Fix the issue precisely. Do not change working parts unnecessarily.
"""


class CoderAgent:
    def __init__(self, provider: str = LLMProvider.GROQ):
        # Default to Groq for speed; falls back to Ollama automatically
        self.provider = provider
        self.max_iterations = 3

    async def generate(self, task: str, language: str = "python") -> dict:
        """Generates code for a given task description."""
        prompt = f"Write {language} code to: {task}"
        code = await llm_chat(prompt, system=CODER_SYSTEM, provider=self.provider)
        code = self._strip_fences(code, language)
        return {
            "code": code,
            "language": language,
            "task": task,
            "provider": self.provider,
            "iterations": 1,
        }

    async def refine(self, code: str, feedback: str, language: str = "python") -> dict:
        """
        Iterative refinement loop — applies feedback to fix or improve code.
        Runs up to max_iterations passes.
        """
        current = code
        for i in range(self.max_iterations):
            prompt = (
                f"This {language} code has an issue:\n\n```{language}\n{current}\n```\n\n"
                f"Issue / Feedback:\n{feedback}\n\nReturn the corrected code only."
            )
            refined = await llm_chat(prompt, system=REFINE_SYSTEM, provider=self.provider)
            refined = self._strip_fences(refined, language)
            if refined != current:
                return {"code": refined, "iterations": i + 1, "refined": True}
            current = refined
        return {"code": current, "iterations": self.max_iterations, "refined": False}

    async def explain(self, code: str) -> str:
        """Returns a plain-English explanation of what the code does."""
        prompt = f"Explain this code clearly in plain English:\n\n```\n{code}\n```"
        return await llm_chat(prompt, provider=self.provider)

    @staticmethod
    def _strip_fences(text: str, language: str = "") -> str:
        """Removes markdown code fences from LLM output."""
        import re
        pattern = rf"```(?:{language})?\n?(.*?)```"
        match = re.search(pattern, text, re.DOTALL)
        return match.group(1).strip() if match else text.strip()
