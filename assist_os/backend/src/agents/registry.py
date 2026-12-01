"""
ASSIST OS — Agent Registry (Step 7)
Central registry for all agent providers: Devika, OpenHands, OpenDAN.
Each provider implements a standard .run(task) interface.
"""
import os
import httpx
from abc import ABC, abstractmethod
from typing import Any


# ── Base Provider Interface ───────────────────────────────────────────────────
class BaseAgentProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def run(self, task: str, context: dict | None = None) -> dict[str, Any]:
        """Execute a task and return structured result."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this provider is configured and reachable."""
        ...


# ── Devika Provider ───────────────────────────────────────────────────────────
class DevikaProvider(BaseAgentProvider):
    """
    Wraps the Devika AI software engineer agent.
    Devika handles planning, research, and autonomous code writing.
    Run Devika locally: git clone https://github.com/stitionai/devika
    """
    name = "devika"

    def __init__(self):
        self.base_url = os.getenv("DEVIKA_URL", "http://localhost:1337")

    def is_available(self) -> bool:
        return bool(os.getenv("DEVIKA_URL"))

    async def run(self, task: str, context: dict | None = None) -> dict[str, Any]:
        if not self.is_available():
            return {"error": "Devika not configured. Set DEVIKA_URL in .env", "provider": self.name}
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                r = await client.post(
                    f"{self.base_url}/api/execute-agent",
                    json={"prompt": task, "base_model": "mistral", "project_name": "assist_os"},
                )
                return {"result": r.json(), "provider": self.name, "task": task}
        except Exception as e:
            return {"error": str(e), "provider": self.name}


# ── OpenHands Provider ────────────────────────────────────────────────────────
class OpenHandsProvider(BaseAgentProvider):
    """
    Interfaces with OpenHands (formerly OpenDevin) agent.
    Excellent for composable agentic tasks and cloud scaling.
    Run: docker run -it ghcr.io/all-hands-ai/openhands:main
    """
    name = "openhands"

    def __init__(self):
        self.base_url = os.getenv("OPENHANDS_URL", "http://localhost:3000")
        self.api_key = os.getenv("OPENHANDS_API_KEY", "")

    def is_available(self) -> bool:
        return bool(os.getenv("OPENHANDS_URL"))

    async def run(self, task: str, context: dict | None = None) -> dict[str, Any]:
        if not self.is_available():
            return {"error": "OpenHands not configured. Set OPENHANDS_URL in .env", "provider": self.name}
        try:
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            async with httpx.AsyncClient(timeout=120) as client:
                r = await client.post(
                    f"{self.base_url}/api/conversations",
                    headers=headers,
                    json={"initial_user_msg": task},
                )
                return {"result": r.json(), "provider": self.name, "task": task}
        except Exception as e:
            return {"error": str(e), "provider": self.name}


# ── OpenDAN Provider ──────────────────────────────────────────────────────────
class OpenDANProvider(BaseAgentProvider):
    """
    Connects to OpenDAN Personal AI OS for user data workflow management.
    Handles personal data pipelines, calendar, file automation.
    """
    name = "opendan"

    def __init__(self):
        self.base_url = os.getenv("OPENDAN_URL", "http://localhost:2718")

    def is_available(self) -> bool:
        return bool(os.getenv("OPENDAN_URL"))

    async def run(self, task: str, context: dict | None = None) -> dict[str, Any]:
        if not self.is_available():
            return {"error": "OpenDAN not configured. Set OPENDAN_URL in .env", "provider": self.name}
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                r = await client.post(
                    f"{self.base_url}/api/task",
                    json={"task": task, "context": context or {}},
                )
                return {"result": r.json(), "provider": self.name, "task": task}
        except Exception as e:
            return {"error": str(e), "provider": self.name}


# ── Registry ──────────────────────────────────────────────────────────────────
class AgentRegistry:
    """Central registry — resolves provider by name and dispatches tasks."""

    _providers: dict[str, BaseAgentProvider] = {}

    def __init__(self):
        self._providers = {
            "devika": DevikaProvider(),
            "openhands": OpenHandsProvider(),
            "opendan": OpenDANProvider(),
        }

    def get(self, name: str) -> BaseAgentProvider | None:
        return self._providers.get(name)

    def list_providers(self) -> list[dict]:
        return [
            {
                "name": p.name,
                "available": p.is_available(),
            }
            for p in self._providers.values()
        ]

    async def dispatch(self, provider_name: str, task: str, context: dict | None = None) -> dict:
        provider = self.get(provider_name)
        if not provider:
            return {"error": f"Unknown provider: {provider_name}"}
        return await provider.run(task, context)


# Singleton instance
registry = AgentRegistry()
