import json
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.agents.graph import AgentGraph
from app.agents.checkpointer import Checkpointer
from app.agents.state import AgentState
from app.automation.alert_receiver import compute_hmac_signature
from app.automation.cooldown import default_cooldown
from app.workers.queue import DurableJobQueue
from app.workers.runner import WorkerRunner
from evals.runner import run_eval_suite
from evals.regression import check_regression

client = TestClient(app)

def test_phase1_health_and_layer0_pipeline():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert "X-Request-ID" in r.headers

    # Valid transition: None -> clarity -> intent -> preview -> confirmation
    s1 = client.post("/api/v1/kernel/step", json={"stage": "clarity", "payload": {"goal": "build"}})
    assert s1.status_code == 200
    s2 = client.post("/api/v1/kernel/step", json={"stage": "intent", "current": "clarity", "payload": {}})
    assert s2.status_code == 200

    # Out-of-order transition rejected
    bad = client.post("/api/v1/kernel/step", json={"stage": "confirmation", "current": "clarity", "payload": {}})
    assert bad.status_code == 400

def test_phase1_ryaag_and_storage_traversal():
    ing = client.post(
        "/api/v1/ryaag/ingest",
        json={"doc_id": "ryaag-dpr", "text": "RYAAG PM MITRA Lucknow PMEGP 35% subsidy garment unit", "metadata": {"city": "Lucknow"}},
    )
    assert ing.status_code == 200
    assert ing.json()["chunks"] >= 1

    q = client.post("/api/v1/ryaag/query", json={"query": "PMEGP subsidy Lucknow", "top_k": 2})
    assert q.status_code == 200
    assert len(q.json()["results"]) >= 1

    # Storage traversal rejected
    trav = client.get("/api/v1/storage/resolve", params={"path": "../../etc/passwd"})
    assert trav.status_code == 400

def test_phase3_agent_graph_checkpoint_and_resume():
    cp = Checkpointer()
    g = AgentGraph(name="three_node_test", checkpointer=cp)
    visited = []

    def node_a(s: AgentState) -> AgentState:
        visited.append("A")
        s.setdefault("artifacts", {})["a"] = 1
        return s

    def node_b(s: AgentState) -> AgentState:
        visited.append("B")
        s.setdefault("artifacts", {})["b"] = 2
        return s

    def node_c(s: AgentState) -> AgentState:
        visited.append("C")
        s.setdefault("artifacts", {})["c"] = s["artifacts"]["a"] + s["artifacts"]["b"]
        return s

    g.add_node("A", node_a).add_node("B", node_b).add_node("C", node_c)
    g.add_edge("A", "B").add_edge("B", "C").add_edge("C", "END").compile()

    # Simulate interruption after node B by saving checkpoint after B and calling resume()
    partial_state: AgentState = {
        "session_id": "sess_resume_test",
        "trace_id": "trace_1",
        "goal": "test resume",
        "current_step_index": 2,
        "artifacts": {"a": 1, "b": 2},
        "status": "running",
    }
    cp.save("sess_resume_test", "B", partial_state)
    final_state = g.resume("sess_resume_test")
    assert final_state["status"] == "completed"
    assert final_state["artifacts"]["c"] == 3
    assert visited == ["C"]

def test_phase3_cyclic_graph_without_max_iterations_raises():
    g = AgentGraph(name="cyclic_bad")
    g.add_node("A", lambda s: s).add_node("B", lambda s: s)
    g.add_edge("A", "B").add_edge("B", "A")
    with pytest.raises(ValueError, match="max_iterations"):
        g.compile()

def test_phase4_tools_and_sandbox_isolation():
    tools_res = client.get("/api/v1/tools")
    assert tools_res.status_code == 200
    names = {t["name"] for t in tools_res.json()["tools"]}
    assert {"ryaag_query", "file_read", "file_write", "sql_query", "code_exec"}.issubset(names)

    # Reading /etc/passwd inside code_exec fails
    bad_exec = client.post(
        "/api/v1/tools/code_exec/invoke",
        json={"args": {"code": "print(open('/etc/passwd').read())"}},
    )
    assert bad_exec.status_code == 400

    # Infinite loop times out
    loop_exec = client.post(
        "/api/v1/tools/code_exec/invoke",
        json={"args": {"code": "while True: pass", "timeout_s": 0.4}},
    )
    assert loop_exec.status_code == 400

    # Safe calculation succeeds
    ok_exec = client.post(
        "/api/v1/tools/code_exec/invoke",
        json={"args": {"code": "print(6 * 7)"}},
    )
    assert ok_exec.status_code == 200
    assert ok_exec.json()["result"]["stdout"].strip() == "42"

def test_phase5_durable_worker_queue_and_dlq():
    q = DurableJobQueue(max_attempts=3)
    q.enqueue("always_fails", {"x": 1})

    def failing_handler(_job):
        raise RuntimeError("simulated worker failure")

    q.drain_with_retries(failing_handler)
    stats = q.stats()
    assert stats["dlq"] == 1
    assert stats["dlq_items"][0]["attempts"] == 3
    assert "simulated worker failure" in stats["dlq_items"][0]["error"]

    # Graceful SIGTERM during a job lets the job finish
    runner = WorkerRunner(queue=q)
    q.enqueue("job_1", {"v": 10})
    q.enqueue("job_2", {"v": 20})

    def sigterm_mid_job(job):
        runner.request_stop()
        return {"done": job["payload"]["v"]}

    processed = runner.run_batch(sigterm_mid_job)
    assert len(processed) == 1
    assert processed[0]["status"] == "completed"
    assert q.stats()["queued"] == 1

def test_phase6_self_healing_alerts_cooldown_and_human_gate():
    default_cooldown.reset()
    payload = {
        "alerts": [
            {"labels": {"alertname": "KernelUnhealthy", "severity": "critical"}}
        ]
    }
    raw = json.dumps(payload).encode("utf-8")
    sig = compute_hmac_signature(raw)

    # First fire triggers restart_kernel remediation graph and completes
    r1 = client.post(
        "/api/v1/alerts/prometheus",
        content=raw,
        headers={"Content-Type": "application/json", "X-Alertmanager-Signature": sig},
    )
    assert r1.status_code == 200
    o1 = r1.json()["outcomes"][0]
    assert o1["status"] == "completed"
    assert o1["graph"] == "restart_kernel"

    # Second fire within cooldown window is suppressed
    r2 = client.post(
        "/api/v1/alerts/prometheus",
        content=raw,
        headers={"Content-Type": "application/json", "X-Alertmanager-Signature": sig},
    )
    assert r2.status_code == 200
    assert r2.json()["outcomes"][0]["status"] == "suppressed"

    # High-risk alert (CanaryRegressionDetected -> rollback_deploy) pauses at human gate
    canary_payload = {
        "alerts": [
            {"labels": {"alertname": "CanaryRegressionDetected", "severity": "critical"}}
        ]
    }
    raw_c = json.dumps(canary_payload).encode("utf-8")
    sig_c = compute_hmac_signature(raw_c)
    r3 = client.post(
        "/api/v1/alerts/prometheus",
        content=raw_c,
        headers={"Content-Type": "application/json", "X-Alertmanager-Signature": sig_c},
    )
    o3 = r3.json()["outcomes"][0]
    assert o3["status"] == "waiting_human"
    sess_id = o3["session_id"]

    # Rejecting the human gate fails the session with reason
    rej = client.post(f"/api/v1/gates/{sess_id}/resolve", json={"response": "reject", "reason": "false alarm"})
    assert rej.status_code == 200
    assert rej.json()["status"] == "failed"
    assert "false alarm" in rej.json()["error"]

def test_phase7_evals_and_regression_detection():
    good_run = run_eval_suite(degrade_prompt=False)
    reg_ok = check_regression(good_run)
    assert reg_ok["passed"] is True

    degraded_run = run_eval_suite(degrade_prompt=True)
    reg_bad = check_regression(degraded_run)
    assert reg_bad["passed"] is False

def test_phase8_policy_engine_and_standing_approvals():
    # Writing to /data/prod/ requires human approval initially
    r1 = client.post(
        "/api/v1/tools/file_write/invoke",
        json={"args": {"path": "/data/prod/config.yaml", "content": "x: 1"}, "session_id": "sess_pol_1", "approved": False},
    )
    assert r1.status_code == 200
    assert r1.json()["result"]["status"] == "requires_approval"

    # Approving once grants a standing approval for the session
    r2 = client.post(
        "/api/v1/tools/file_write/invoke",
        json={"args": {"path": "prod_ok.txt", "content": "approved"}, "session_id": "sess_pol_1", "approved": True},
    )
    assert r2.status_code == 200

    audit = client.get("/api/v1/policy/audit").json()["decisions"]
    assert any(d["action"] == "require_approval" for d in audit)

def test_openai_shim_and_openwebui_curated_spec():
    models = client.get("/v1/models")
    assert models.status_code == 200
    assert any(m["id"] == "qwen2.5-coder:7b" for m in models.json()["data"])

    chat = client.post(
        "/v1/chat/completions",
        json={"model": "assist-kernel-default", "messages": [{"role": "user", "content": "Check RYAAG subsidy"}], "stream": False},
    )
    assert chat.status_code == 200
    assert "ASSIST OS Kernel" in chat.json()["choices"][0]["message"]["content"]

    # Streaming SSE format check
    with client.stream(
        "POST",
        "/v1/chat/completions",
        json={"model": "assist-kernel-default", "messages": [{"role": "user", "content": "Stream code test"}], "stream": True},
    ) as resp:
        assert resp.status_code == 200
        body_lines = [ (line.decode() if isinstance(line, bytes) else line).strip() for line in resp.iter_lines() if (line.decode() if isinstance(line, bytes) else line).strip() ]
        assert any(line.startswith("data: {") for line in body_lines)
        assert body_lines[-1] == "data: [DONE]"

    # Curated OpenAPI spec exposes openwebui-tagged tools and hides admin endpoints
    spec = client.get("/openapi-tools.json").json()
    assert "/api/v1/ryaag/query" in spec["paths"]
    assert "/api/v1/admin/rotate-keys" not in spec["paths"]
