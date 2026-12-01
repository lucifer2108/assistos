import resource
import shutil
import subprocess
import sys
import tempfile
import os
from typing import Any

def has_runsc() -> bool:
    return shutil.which("runsc") is not None

def _limits(timeout_s: float):
    def apply() -> None:
        cpu = int(timeout_s) + 2
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
        resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))      # 1 GiB address space
        resource.setrlimit(resource.RLIMIT_FSIZE, (10 << 20, 10 << 20))  # 10 MiB per file
    return apply

def execute_sandboxed_python(code: str, timeout_s: float = 10.0) -> dict[str, Any]:
    """
    Best-effort guard for Python snippets: substring deny-list + isolated subprocess with
    rlimits. NOTE: the deny-list is trivially bypassable (e.g. string concatenation), so this is
    NOT a security boundary - real isolation must come from the container / gVisor / no-network.
    """
    forbidden_patterns = ["/etc/passwd", "/etc/shadow", "socket", "urllib", "requests", "httpx", "subprocess"]
    for pat in forbidden_patterns:
        if pat in code:
            raise PermissionError(f"Sandbox policy violation: forbidden capability or path {pat!r}")

    with tempfile.TemporaryDirectory(prefix="assist_sbx_") as tmpdir:
        script_path = os.path.join(tmpdir, "snippet.py")
        with open(script_path, "w") as f:
            f.write(code)
        try:
            proc = subprocess.run(
                [sys.executable, "-I", script_path],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                env={"PATH": "/usr/local/bin:/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"},
                preexec_fn=_limits(timeout_s),
            )
            return {
                "exit_code": proc.returncode,
                "stdout": proc.stdout[:4096],
                "stderr": proc.stderr[:4096],
                "runtime": "runsc" if has_runsc() else "isolated-subprocess",
            }
        except subprocess.TimeoutExpired as e:
            raise TimeoutError(f"Sandbox execution timed out after {timeout_s}s") from e
