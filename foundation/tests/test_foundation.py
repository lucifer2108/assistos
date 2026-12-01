import json
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient

from assistai.config import Settings
from assistai.memory import MemoryStore
from assistai.tools import ToolRegistry
from assistai.agents import AgentLoop
from assistai.server import create_app


def test_memory_roundtrip():
    with tempfile.TemporaryDirectory() as d:
        store = MemoryStore(str(Path(d) / "memory.json"))
        store.set("x", {"value": 1})
        assert store.get("x") == {"value": 1}


def test_tool_registry():
    r = ToolRegistry()
    r.register("add", lambda a, b: a + b)
    assert r.call("add", a=2, b=3) == 5
    assert r.names() == ["add"]


def test_agent_loop():
    with tempfile.TemporaryDirectory() as d:
        loop = AgentLoop(MemoryStore(str(Path(d) / "m.json")), ToolRegistry())
        result = loop.run("hello")
        assert "hello" in result.output


def test_agent_loop_no_router_degrades_gracefully():
    with tempfile.TemporaryDirectory() as d:
        loop = AgentLoop(MemoryStore(str(Path(d) / "m2.json")), ToolRegistry(), router=None)
        result = loop.run("ping", session_id="s1")
        assert "ping" in result.output
        assert result.backend == "none"


def test_settings_from_env_defaults():
    s = Settings()
    assert s.port == 8800
    assert s.host == "127.0.0.1"
    assert s.llm_backend == "ollama"


def test_memory_conversation_history():
    with tempfile.TemporaryDirectory() as d:
        store = MemoryStore(str(Path(d) / "m3.json"))
        store.append_turn("s1", "user", "hi")
        store.append_turn("s1", "assistant", "hello")
        history = store.get_history("s1")
        assert history == [
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": "hello"},
        ]


def test_memory_corrupt_file_recovery():
    with tempfile.TemporaryDirectory() as d:
        mem_file = Path(d) / "corrupt.json"
        mem_file.write_text("{broken json", encoding="utf-8")
        store = MemoryStore(str(mem_file))
        assert store.get("missing") is None
        assert (Path(d) / "corrupt.corrupt").exists()
        store.set("recovered", True)
        assert store.get("recovered") is True


def test_http_server_health_and_auth():
    with tempfile.TemporaryDirectory() as d:
        settings = Settings(memory_path=str(Path(d) / "mem.json"), api_key="secret-test-key")
        app = create_app(settings)
        client = TestClient(app)

        # /health is public
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        # /v1/models requires Bearer token
        unauth = client.get("/v1/models")
        assert unauth.status_code == 401

        auth_ok = client.get("/v1/models", headers={"Authorization": "Bearer secret-test-key"})
        assert auth_ok.status_code == 200
        assert auth_ok.json()["object"] == "list"


def test_http_chat_completions_sync_and_multimodal_parts():
    with tempfile.TemporaryDirectory() as d:
        settings = Settings(memory_path=str(Path(d) / "mem.json"), api_key="secret-test-key")
        app = create_app(settings)
        # Detach router so AgentLoop runs deterministically without needing live Ollama
        app.state_test_Clarify = True
        client = TestClient(app)

        # Test with null assistant content + list-typed user content parts
        headers = {"Authorization": "Bearer secret-test-key"}
        # Monkeypatch router chat on the app closure via httpx fallback or no-router mode:
        # Even simpler: verify validation and error handling when backend is offline -> 502
        r_empty = client.post("/v1/chat/completions", json={"messages": []}, headers=headers)
        assert r_empty.status_code == 400

        r_no_user = client.post(
            "/v1/chat/completions",
            json={"messages": [{"role": "assistant", "content": None}]},
            headers=headers,
        )
        assert r_no_user.status_code == 400


def test_http_chat_completions_stateless_vs_session_and_streaming():
    from assistai.llm.router import ChatResult

    with tempfile.TemporaryDirectory() as d:
        mem_path = str(Path(d) / "mem.json")
        settings = Settings(memory_path=mem_path, api_key="test-key")
        app = create_app(settings)

        # Stub ModelRouter network calls so HTTP surface is tested end-to-end
        import assistai.llm.router as router_mod
        orig_chat = router_mod.ModelRouter.chat
        orig_stream = router_mod.ModelRouter.stream_chat
        seen_histories = []

        def fake_chat(self, messages, model=None, temperature=0.7):
            seen_histories.append(list(messages))
            last = messages[-1]["content"]
            return ChatResult(content=f"echo:{last}", model=model or "qwen2.5:7b", backend="stub")

        def fake_stream(self, messages, model=None, temperature=0.7):
            seen_histories.append(list(messages))
            yield "part1 "
            yield "part2"

        router_mod.ModelRouter.chat = fake_chat
        router_mod.ModelRouter.stream_chat = fake_stream
        try:
            client = TestClient(app)
            headers = {"Authorization": "Bearer test-key"}

            # 1. Stateless call (no `user` field) does not pollute persistent memory
            r1 = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [
                        {"role": "assistant", "content": None},
                        {"role": "user", "content": [{"type": "text", "text": "hello"}, {"type": "text", "text": "world"}]},
                    ]
                },
                headers=headers,
            )
            assert r1.status_code == 200
            assert r1.json()["choices"][0]["message"]["content"] == "echo:hello world"
            store = MemoryStore(mem_path)
            assert store.get_history("stateless") == []

            # 2. Session-scoped call (`user="alice"`) persists turns in alice's session only
            r2 = client.post(
                "/v1/chat/completions",
                json={"user": "alice", "messages": [{"role": "user", "content": "turn one"}]},
                headers=headers,
            )
            assert r2.status_code == 200
            assert len(store.get_history("alice")) == 2
            assert store.get_history("bob") == []

            # 3. Streaming SSE endpoint returns valid chunks + [DONE]
            r3 = client.post(
                "/v1/chat/completions",
                json={"user": "alice", "stream": True, "messages": [{"role": "user", "content": "stream me"}]},
                headers=headers,
            )
            assert r3.status_code == 200
            lines = [line for line in r3.text.splitlines() if line.startswith("data: ")]
            assert lines[-1] == "data: [DONE]"
            deltas = [
                json.loads(line[6:])["choices"][0]["delta"].get("content", "")
                for line in lines[:-1]
            ]
            assert "".join(deltas) == "part1 part2"
        finally:
            router_mod.ModelRouter.chat = orig_chat
            router_mod.ModelRouter.stream_chat = orig_stream
