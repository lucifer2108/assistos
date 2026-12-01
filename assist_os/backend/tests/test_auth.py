"""
Operational Integration & Security Tests for ASSIST OS Backend (v6.2)
Includes:
  1. Async SQLAlchemy/HTTPX tests (run when pytest-asyncio + aiosqlite are installed)
  2. Synchronous FastAPI TestClient integration tests across all 21 routers, RBAC gates,
     MemoryManager.store, Knowledge 7-stage pipeline, Governance Guard, SecretVault AEAD,
     TerminalExecutor allowlist, EventBus, TeamBrain, MCP bridge, and Training endpoints.
"""
import os
os.environ.setdefault("AUTH_JWT_SECRET", "test-only-secret-not-for-production-0123456789abcdef")

from fastapi.testclient import TestClient
from src.main import app, mounted_routers
from src.auth.service import create_access_token, _MEM_USERS
from src.security.engine import vault, audit_log

try:
    import pytest
    from httpx import AsyncClient
    _HAS_PYTEST = True
except ImportError:
    pytest = None  # type: ignore
    AsyncClient = object  # type: ignore
    _HAS_PYTEST = False

TEST_USER = {
    "first_name": "Test",
    "username": "testuser",
    "email": "test@assistos.dev",
    "password": "SecurePass123",
    "age": 25,
}

if _HAS_PYTEST and pytest is not None:
    @pytest.mark.asyncio
    async def test_register_user(client: AsyncClient):
        response = await client.post("/auth/users", json=TEST_USER)
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == TEST_USER["email"]
        assert data["username"] == TEST_USER["username"]
        assert "id" in data

    @pytest.mark.asyncio
    async def test_register_duplicate_email(client: AsyncClient):
        await client.post("/auth/users", json=TEST_USER)
        response = await client.post("/auth/users", json=TEST_USER)
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_login_and_get_token(client: AsyncClient):
        await client.post("/auth/users", json=TEST_USER)
        response = await client.post(
            "/auth/token",
            data={"username": TEST_USER["email"], "password": TEST_USER["password"]},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_get_me_authenticated(client: AsyncClient):
        await client.post("/auth/users", json=TEST_USER)
        token_resp = await client.post(
            "/auth/token",
            data={"username": TEST_USER["email"], "password": TEST_USER["password"]},
        )
        token = token_resp.json()["access_token"]
        response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert response.json()["email"] == TEST_USER["email"]


# ── Synchronous TestClient Suite (Runs in both pytest and bare Python 3.11+) ──
sync_client = TestClient(app)


def _operator_headers() -> dict[str, str]:
    token = create_access_token(subject="00000000-0000-0000-0000-000000000001", role="operator")
    return {"Authorization": f"Bearer {token}"}


def _admin_headers() -> dict[str, str]:
    token = create_access_token(subject="00000000-0000-0000-0000-000000000099", role="admin")
    return {"Authorization": f"Bearer {token}"}


def test_sync_all_21_routers_mounted():
    expected = {
        "src.auth.router",
        "src.posts.router",
        "src.agents.router",
        "src.memory.router",
        "src.telemetry.router",
        "src.kernel.router",
        "src.models.router",
        "src.voice.router",
        "src.gateway.router",
        "src.mcp_server.router",
        "src.browser.router",
        "src.governance.router",
        "src.knowledge.router",
        "src.team_brain.router",
        "src.event_bus.router",
        "src.security.router",
        "src.admin.router",
        "src.workflows.router",
        "src.agents.registry_router",
        "src.connectors.router",
        "src.training.router",
    }
    assert expected.issubset(set(mounted_routers)), f"Missing routers: {expected - set(mounted_routers)}"

    r = sync_client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "operational"
    assert len(r.json()["mounted_routers"]) == 21


def test_sync_rbac_enforcement_across_protected_and_admin_routes():
    for path in ["/agents/providers", "/memory/collections", "/kernel/status", "/sprint-a/status", "/admin/overview"]:
        res = sync_client.get(path)
        assert res.status_code == 401, f"Expected 401 on {path}, got {res.status_code}"

    op_hdr = _operator_headers()
    assert sync_client.get("/agents/providers", headers=op_hdr).status_code == 200
    assert sync_client.get("/kernel/status", headers=op_hdr).status_code == 200
    assert sync_client.get("/sprint-a/status", headers=op_hdr).status_code == 200
    assert sync_client.get("/admin/overview", headers=op_hdr).status_code == 403
    assert sync_client.get("/security/vault/status", headers=op_hdr).status_code == 403

    adm_hdr = _admin_headers()
    ov = sync_client.get("/admin/overview", headers=adm_hdr)
    assert ov.status_code == 200
    assert "system" in ov.json()
    assert sync_client.get("/admin/keys/status", headers=adm_hdr).status_code == 200


def test_sync_governance_role_binding_and_ssrf_url_blocking():
    op_hdr = _operator_headers()
    adm_hdr = _admin_headers()

    r_spoof = sync_client.post(
        "/governance/check",
        json={"action": "vault.write", "agent_id": "a1", "agent_role": "admin", "payload": {}},
        headers=op_hdr,
    )
    assert r_spoof.status_code == 200
    assert r_spoof.json()["effective_role"] == "operator"
    assert r_spoof.json()["allowed"] is False

    for bad_url in ["http://127.0.0.1:8000", "http://127.1/admin", "http://169.254.169.254/latest/meta-data", "http://[::1]:8000"]:
        r_nav = sync_client.post(
            "/governance/check",
            json={"action": "browser.navigate", "agent_id": "b1", "agent_role": "browser_agent", "payload": {"url": bad_url}},
            headers=adm_hdr,
        )
        assert r_nav.status_code == 200
        assert r_nav.json()["allowed"] is False, f"URL should have been blocked: {bad_url}"


def test_sync_memory_connectors_mcp_and_knowledge_pipeline():
    op_hdr = _operator_headers()

    r_conn = sync_client.post(
        "/connectors/text/ingest",
        params={"text": "RYAAG PM MITRA Park Lucknow garment manufacturing unit", "source": "blueprint", "collection": "ryaag_test"},
        headers=op_hdr,
    )
    assert r_conn.status_code == 200
    assert r_conn.json()["status"] == "stored"
    assert r_conn.json()["result"]["stored"] >= 1

    r_mcp_store = sync_client.post(
        "/mcp/tools/memory_store",
        json={"text": "PMEGP capital subsidy is 35 percent up to 50 lakh INR", "metadata": {"source": "dpr"}, "collection": "ryaag_test"},
        headers=op_hdr,
    )
    assert r_mcp_store.status_code == 200
    assert r_mcp_store.json()["result"]["stored"] >= 1

    r_mcp_search = sync_client.post(
        "/mcp/tools/memory_search",
        json={"query": "PMEGP subsidy Lucknow", "top_k": 3, "collection": "ryaag_test"},
        headers=op_hdr,
    )
    assert r_mcp_search.status_code == 200
    assert "[MEMORY CONTEXT]" in r_mcp_search.json()["results"]

    r_know = sync_client.post(
        "/knowledge/ingest/text",
        json={
            "text": "def compute_subsidy(capex: float) -> float:\n    return min(capex * 0.35, 1750000.0)\n# RYAAG garment calculation",
            "source": "subsidy.py",
            "collection": "code_kb",
        },
        headers=op_hdr,
    )
    assert r_know.status_code == 200
    assert r_know.json()["success"] is True
    assert r_know.json()["doc_type"] == "code"

    r_status = sync_client.get("/knowledge/pipeline/status", headers=op_hdr)
    assert r_status.status_code == 200
    assert r_status.json()["dedup_hashes_tracked"] >= 1


def test_sync_secret_vault_encryption_and_audit_chain():
    adm_hdr = _admin_headers()

    r_set = sync_client.post("/security/vault/set", json={"key": "GROQ_PROD_KEY", "value": "gsk_live_987654321"}, headers=adm_hdr)
    assert r_set.status_code == 200
    raw = vault.raw_token("GROQ_PROD_KEY")
    assert raw is not None and raw.startswith("v1:") and "gsk_live_987654321" not in raw
    assert vault.get("GROQ_PROD_KEY") == "gsk_live_987654321"

    r_stat = sync_client.get("/security/vault/status", headers=adm_hdr)
    assert r_stat.status_code == 200
    assert r_stat.json()["secrets"]["GROQ_PROD_KEY"].startswith("gsk_")
    assert "987654321" not in r_stat.json()["secrets"]["GROQ_PROD_KEY"]

    r_aud = sync_client.get("/security/audit/logs", headers=adm_hdr)
    assert r_aud.status_code == 200
    assert r_aud.json()["chain_valid"] is True


def test_sync_terminal_executor_and_remaining_routers():
    op_hdr = _operator_headers()
    adm_hdr = _admin_headers()

    assert sync_client.post("/workflows/terminal", params={"command": "pwd"}, headers=op_hdr).status_code == 403
    r_pwd = sync_client.post("/workflows/terminal", params={"command": "pwd"}, headers=adm_hdr)
    assert r_pwd.status_code == 200
    assert r_pwd.json()["success"] is True

    r_bad = sync_client.post("/workflows/terminal", params={"command": "python3 -c 'print(1)'"}, headers=adm_hdr)
    assert r_bad.status_code == 200
    assert r_bad.json()["success"] is False

    assert sync_client.get("/telemetry/snapshot", headers=op_hdr).status_code == 200
    assert sync_client.get("/telemetry/prometheus", headers=op_hdr).status_code == 200

    r_tb = sync_client.post(
        "/team-brain/decisions",
        json={
            "decision_type": "model_selection",
            "context": "16GB workstation",
            "decision_made": "qwen2.5-coder:7b",
            "reasoning_summary": "Fits in 8GB VRAM/RAM budget with 8192 context",
            "confidence": 0.94,
        },
        headers=op_hdr,
    )
    assert r_tb.status_code == 200
    assert r_tb.json()["recorded"] is True

    r_ev = sync_client.get("/events/stats", headers=op_hdr)
    assert r_ev.status_code == 200
    assert r_ev.json()["stats"]["published"] >= 1

    r_ax = sync_client.post("/training/axolotl/config", headers=adm_hdr)
    assert r_ax.status_code == 200
    assert "config_path" in r_ax.json()
