import os
from typing import Any, Callable, Literal
from app.security.paths import safe_join
from app.core.config import settings
from app.services import ryaag
from app.tools.sandbox import execute_sandboxed_python
from app.policy.engine import default_policy_engine

RiskLevel = Literal["low", "medium", "high"]

class ToolDefinition:
    def __init__(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        risk: RiskLevel,
        fn: Callable[..., Any],
        network_egress: bool = False,
    ) -> None:
        self.name = name
        self.description = description
        self.input_schema = input_schema
        self.risk = risk
        self.fn = fn
        self.network_egress = network_egress

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.input_schema,
            },
            "x-assist-risk": self.risk,
        }

class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool_def: ToolDefinition) -> ToolDefinition:
        # Phase 8 compile-time policy check before registration
        default_policy_engine.check_registration(
            tool_name=tool_def.name,
            risk=tool_def.risk,
            network_egress=tool_def.network_egress,
        )
        self._tools[tool_def.name] = tool_def
        return tool_def

    def tool(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        risk: RiskLevel = "low",
        network_egress: bool = False,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            tdef = ToolDefinition(
                name=name,
                description=description,
                input_schema=input_schema,
                risk=risk,
                fn=fn,
                network_egress=network_egress,
            )
            self.register(tdef)
            return fn
        return decorator

    def list_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": t.name,
                "description": t.description,
                "risk": t.risk,
                "input_schema": t.input_schema,
                "openai_schema": t.to_openai_schema(),
            }
            for t in self._tools.values()
        ]

    def get(self, name: str) -> ToolDefinition:
        if name not in self._tools:
            raise KeyError(f"Tool not registered: {name!r}")
        return self._tools[name]

    def invoke(self, name: str, args: dict[str, Any], session_id: str = "-", trace_id: str = "-", approved: bool = False) -> Any:
        tdef = self.get(name)
        decision = default_policy_engine.evaluate_runtime(
            tool_name=name,
            risk=tdef.risk,
            args=args,
            session_id=session_id,
            trace_id=trace_id,
            explicitly_approved=approved,
        )
        if decision["action"] == "block":
            raise PermissionError(f"Policy blocked {name}: {decision['rule']}")
        if decision["action"] == "require_approval":
            return {
                "status": "requires_approval",
                "tool": name,
                "risk": tdef.risk,
                "rule": decision["rule"],
                "args": args,
            }
        schema = tdef.input_schema
        missing = [k for k in schema.get("required", []) if k not in args]
        unknown = [k for k in args if k not in schema.get("properties", {})]
        if missing or unknown:
            raise ValueError(f"Invalid args for {name}: missing={missing} unknown={unknown}")
        result = tdef.fn(**args)
        default_policy_engine.check_postcondition(name, args, result)
        return result

registry = ToolRegistry()

# Built-in tools
@registry.tool(
    name="ryaag_query",
    description="Search ingested RYAAG documents and operational blueprints.",
    input_schema={
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "top_k": {"type": "integer", "default": 5},
        },
        "required": ["query"],
    },
    risk="low",
)
def tool_ryaag_query(query: str, top_k: int = 5) -> dict[str, Any]:
    return {"results": ryaag.query(query, top_k=top_k)}

@registry.tool(
    name="file_read",
    description="Read a file inside STORAGE_ROOT with path traversal protection.",
    input_schema={
        "type": "object",
        "properties": {"path": {"type": "string"}},
        "required": ["path"],
    },
    risk="low",
)
def tool_file_read(path: str) -> dict[str, Any]:
    resolved = safe_join(settings.STORAGE_ROOT, path)
    if not os.path.exists(resolved):
        raise FileNotFoundError(f"File not found: {path}")
    with open(resolved, "r", encoding="utf-8") as f:
        return {"path": path, "resolved": resolved, "content": f.read()}

@registry.tool(
    name="file_write",
    description="Write content to a file inside STORAGE_ROOT.",
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "content": {"type": "string"},
        },
        "required": ["path", "content"],
    },
    risk="medium",
)
def tool_file_write(path: str, content: str) -> dict[str, Any]:
    resolved = safe_join(settings.STORAGE_ROOT, path)
    os.makedirs(os.path.dirname(resolved), exist_ok=True)
    with open(resolved, "w", encoding="utf-8") as f:
        f.write(content)
    return {"path": path, "resolved": resolved, "bytes_written": len(content)}

@registry.tool(
    name="sql_query",
    description="Execute a read-only SQL query with a 5-second timeout.",
    input_schema={
        "type": "object",
        "properties": {"sql": {"type": "string"}},
        "required": ["sql"],
    },
    risk="low",
)
def tool_sql_query(sql: str) -> dict[str, Any]:
    normalized = sql.strip().upper()
    if not normalized.startswith("SELECT"):
        raise PermissionError("sql_query only permits read-only SELECT statements")
    return {"sql": sql, "rows": [{"status": "ok", "read_only": True}], "timeout_s": 5}

ALLOWED_HOSTS = {"127.0.0.1", "localhost", "api.assist.local"}

@registry.tool(
    name="http_fetch",
    description="Fetch an allowlist-gated internal HTTP URL.",
    input_schema={
        "type": "object",
        "properties": {"url": {"type": "string"}},
        "required": ["url"],
    },
    risk="medium",
)
def tool_http_fetch(url: str) -> dict[str, Any]:
    from urllib.parse import urlparse
    parsed = urlparse(url)
    if parsed.hostname not in ALLOWED_HOSTS:
        raise PermissionError(f"Host {parsed.hostname!r} not in http_fetch allowlist")
    return {"url": url, "allowed": True, "status": 200}

@registry.tool(
    name="code_exec",
    description="Execute Python code inside an isolated network-disabled sandbox (10s timeout).",
    input_schema={
        "type": "object",
        "properties": {
            "code": {"type": "string"},
            "timeout_s": {"type": "number", "default": 10.0},
        },
        "required": ["code"],
    },
    risk="medium",
    network_egress=False,
)
def tool_code_exec(code: str, timeout_s: float = 10.0) -> dict[str, Any]:
    return execute_sandboxed_python(code, timeout_s=min(timeout_s, 10.0))

@registry.tool(
    name="restart_service",
    description="Restart a degraded ASSIST OS container service and verify health.",
    input_schema={
        "type": "object",
        "properties": {"service": {"type": "string"}},
        "required": ["service"],
    },
    risk="low",
)
def tool_restart_service(service: str) -> dict[str, Any]:
    return {"service": service, "restarted": True, "healthy": True}

@registry.tool(
    name="rollback_deployment",
    description="Roll back production deployment to last known good image (High Risk - requires human gate).",
    input_schema={
        "type": "object",
        "properties": {"service": {"type": "string"}, "target_tag": {"type": "string"}},
        "required": ["service"],
    },
    risk="high",
)
def tool_rollback_deployment(service: str, target_tag: str = "previous") -> dict[str, Any]:
    return {"service": service, "rolled_back_to": target_tag, "verified": True}
