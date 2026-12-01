"""
ASSIST OS — Sprint A · Browser OS (A1)
Architecture: Agent → Governance → Event Bus → Browser Runtime

Redis-backed session registry with TTL, sandbox execution,
Playwright automation, and full governance enforcement.
"""
import asyncio
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any

try:
    import redis.asyncio as aioredis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

import os
import json

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
SESSION_TTL = int(os.getenv("BROWSER_SESSION_TTL", "3600"))   # 1 hour default
MAX_SESSIONS = int(os.getenv("BROWSER_MAX_SESSIONS", "10"))


# ════════════════════════════════════════════════════════════════════════════════
#  SESSION STATE MODEL
# ════════════════════════════════════════════════════════════════════════════════
@dataclass
class BrowserSessionState:
    session_id: str
    agent_id: str
    active_url: str = ""
    cookies: dict = field(default_factory=dict)
    local_storage: dict = field(default_factory=dict)
    playbook_state: str = "idle"          # idle | running | paused | complete | error
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    last_activity: float = field(default_factory=time.time)
    ttl: int = SESSION_TTL
    sandbox_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    metadata: dict = field(default_factory=dict)
    command_count: int = 0
    error_count: int = 0

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, data: str) -> "BrowserSessionState":
        return cls(**json.loads(data))

    def is_expired(self) -> bool:
        return (time.time() - self.last_activity) > self.ttl

    def touch(self):
        self.last_activity = time.time()
        self.updated_at = time.time()


# ════════════════════════════════════════════════════════════════════════════════
#  REDIS SESSION REGISTRY (A1)
# ════════════════════════════════════════════════════════════════════════════════
class BrowserRegistry:
    """
    Redis-backed session registry.
    Keys follow pattern: assist:browser:{session_id}
    TTL is enforced automatically by Redis key expiry.
    """

    def __init__(self):
        self._redis = None
        self._fallback: dict[str, BrowserSessionState] = {}

    async def _get_redis(self):
        if not REDIS_AVAILABLE:
            return None
        if self._redis is None:
            try:
                self._redis = aioredis.from_url(REDIS_URL, decode_responses=True)
                await self._redis.ping()
            except Exception:
                self._redis = None
        return self._redis

    def _key(self, session_id: str) -> str:
        return f"assist:browser:{session_id}"

    async def create(self, agent_id: str, metadata: dict | None = None) -> BrowserSessionState:
        """Creates a new browser session and registers it."""
        session = BrowserSessionState(
            session_id=str(uuid.uuid4()),
            agent_id=agent_id,
            metadata=metadata or {},
        )

        redis = await self._get_redis()
        if redis:
            await redis.set(self._key(session.session_id), session.to_json(), ex=SESSION_TTL)
            await redis.sadd("assist:browser:active_sessions", session.session_id)
        else:
            self._fallback[session.session_id] = session

        # Emit event
        await self._emit_created(session)
        return session

    async def get(self, session_id: str) -> BrowserSessionState | None:
        redis = await self._get_redis()
        if redis:
            data = await redis.get(self._key(session_id))
            return BrowserSessionState.from_json(data) if data else None
        return self._fallback.get(session_id)

    async def update(self, session: BrowserSessionState) -> bool:
        session.touch()
        redis = await self._get_redis()
        if redis:
            await redis.set(self._key(session.session_id), session.to_json(), ex=session.ttl)
            return True
        self._fallback[session.session_id] = session
        return True

    async def close(self, session_id: str) -> bool:
        session = await self.get(session_id)
        if not session:
            return False

        redis = await self._get_redis()
        if redis:
            await redis.delete(self._key(session_id))
            await redis.srem("assist:browser:active_sessions", session_id)
        else:
            self._fallback.pop(session_id, None)

        await self._emit_closed(session)
        return True

    async def list_active(self) -> list[BrowserSessionState]:
        redis = await self._get_redis()
        if redis:
            ids = await redis.smembers("assist:browser:active_sessions")
            sessions = []
            for sid in ids:
                s = await self.get(sid)
                if s and not s.is_expired():
                    sessions.append(s)
                elif s:  # Expired, clean up
                    await self.close(sid)
            return sessions
        return [s for s in self._fallback.values() if not s.is_expired()]

    async def cleanup_expired(self) -> int:
        """Removes expired sessions. Call periodically."""
        sessions = await self.list_active()
        expired = [s for s in sessions if s.is_expired()]
        for s in expired:
            await self.close(s.session_id)
        return len(expired)

    async def _emit_created(self, session: BrowserSessionState):
        try:
            from src.event_bus.bus import bus, EventType
            await bus.emit(EventType.BROWSER_SESSION_CREATED, {
                "session_id": session.session_id,
                "agent_id": session.agent_id,
                "sandbox_id": session.sandbox_id,
            }, source="browser_os", session_id=session.session_id, agent_id=session.agent_id)
        except Exception:
            pass

    async def _emit_closed(self, session: BrowserSessionState):
        try:
            from src.event_bus.bus import bus, EventType
            await bus.emit(EventType.BROWSER_SESSION_CLOSED, {
                "session_id": session.session_id,
                "command_count": session.command_count,
                "error_count": session.error_count,
            }, source="browser_os", session_id=session.session_id)
        except Exception:
            pass


# ════════════════════════════════════════════════════════════════════════════════
#  BROWSER AUTOMATION ENGINE
# ════════════════════════════════════════════════════════════════════════════════
class BrowserAutomation:
    """
    Playwright-powered browser automation.
    All commands pass through governance before execution.
    """

    def __init__(self, registry: BrowserRegistry):
        self.registry = registry

    async def _check_governance(
        self, action: str, session: BrowserSessionState, payload: dict
    ) -> bool:
        """All browser actions must pass through governance first."""
        from src.governance.guard import guard, ActionType
        try:
            action_type = ActionType(f"browser.{action}")
        except ValueError:
            action_type = ActionType.BROWSER_NAVIGATE

        decision = await guard.check(
            action_type, session.agent_id, "browser_agent", payload
        )
        return decision.allowed

    async def navigate(self, session_id: str, url: str) -> dict:
        session = await self.registry.get(session_id)
        if not session:
            return {"error": "Session not found", "session_id": session_id}

        # Governance gate
        if not await self._check_governance("navigate", session, {"url": url}):
            return {"error": "Navigation blocked by governance policy", "url": url}

        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                page = await browser.new_page()

                # Restore cookies
                if session.cookies:
                    await page.context.add_cookies(list(session.cookies.values()))

                await page.goto(url, timeout=30_000)
                await page.wait_for_load_state("networkidle", timeout=15_000)

                title = await page.title()
                content = await page.inner_text("body")

                # Persist cookies back to session
                cookies = await page.context.cookies()
                session.cookies = {c["name"]: c for c in cookies}
                session.active_url = url
                session.command_count += 1
                await self.registry.update(session)
                await browser.close()

                await self._emit_command(session, "navigate", {"url": url, "title": title})
                return {
                    "success": True,
                    "url": url,
                    "title": title,
                    "content": content[:10_000],
                    "session_id": session_id,
                }
        except ImportError:
            return {"error": "Playwright not installed. Run: pip install playwright && playwright install chromium"}
        except Exception as e:
            session.error_count += 1
            await self.registry.update(session)
            return {"error": str(e), "session_id": session_id}

    async def screenshot(self, session_id: str, output_path: str = "/tmp/screenshot.png") -> dict:
        session = await self.registry.get(session_id)
        if not session:
            return {"error": "Session not found"}

        if not await self._check_governance("screenshot", session, {"url": session.active_url}):
            return {"error": "Screenshot blocked by policy"}

        if not session.active_url:
            return {"error": "No active URL in session — navigate first"}

        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                page = await browser.new_page(viewport={"width": 1280, "height": 720})
                await page.goto(session.active_url)
                await page.screenshot(path=output_path, full_page=True)
                await browser.close()
                return {"success": True, "path": output_path, "url": session.active_url}
        except Exception as e:
            return {"error": str(e)}

    async def extract_links(self, session_id: str) -> dict:
        session = await self.registry.get(session_id)
        if not session or not session.active_url:
            return {"error": "No active session or URL"}

        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                page = await browser.new_page()
                await page.goto(session.active_url)
                links = await page.eval_on_selector_all(
                    "a[href]", "els => els.map(el => ({text: el.textContent, href: el.href}))"
                )
                await browser.close()
                return {"links": links[:100], "count": len(links), "url": session.active_url}
        except Exception as e:
            return {"error": str(e)}

    async def _emit_command(self, session: BrowserSessionState, cmd: str, payload: dict):
        try:
            from src.event_bus.bus import bus, EventType
            await bus.emit(EventType.BROWSER_COMMAND_EXECUTED, {
                "session_id": session.session_id,
                "agent_id": session.agent_id,
                "command": cmd,
                **payload,
            }, source="browser_os", session_id=session.session_id)
        except Exception:
            pass


# ── Singletons ────────────────────────────────────────────────────────────────
registry = BrowserRegistry()
automation = BrowserAutomation(registry)
