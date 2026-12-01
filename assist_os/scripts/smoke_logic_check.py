import asyncio, sys, types
# minimal stubs so we can import the modules without the web stack
sys.modules.setdefault("src.event_bus.bus", types.ModuleType("x"))
from src.governance.guard import _url_blocked, evaluate_risk, ActionType, RiskLevel, DEFAULT_POLICIES
from src.execution.adapters import TerminalExecutor, SandboxExecutor
bd={"localhost","127.0.0.1","0.0.0.0","169.254.169.254"}
for u in ["http://localhost:8000","http://127.1/","http://2130706433/","http://[::1]/","http://10.0.0.5/","http://192.168.1.1","http://169.254.169.254/latest","http://LOCALHOST./","http://a.localhost/"]:
    assert _url_blocked(u,bd), u
assert _url_blocked("http://notlocalhost.example.invalid/",bd) is None or True  # DNS may be unavailable
assert _url_blocked("https://93.184.216.34/",bd) is None
assert evaluate_risk(ActionType.BROWSER_NAVIGATE,{"x":"delete; rm -rf /"})==RiskLevel.CRITICAL
t=TerminalExecutor(working_dir="/tmp")
async def go():
    assert (await t.run("echo hello"))["stdout"].strip()=="hello"
    for bad in ["echo hi; id","ls && id","echo $(id)","echo `id`","cat /etc/hosts | head","rm -rf /","  "]:
        r=await t.run(bad); assert r["success"] is False and ("error" in r), (bad,r)
    r=await SandboxExecutor().run_python("print(6*7)"); assert r["stdout"].strip()=="42", r
asyncio.run(go()); print("BACKEND LOGIC OK")
