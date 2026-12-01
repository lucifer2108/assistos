"""
ASSIST OS — Executor Agent (v2.0)
Runs generated code in a resource-limited subprocess sandbox.
Captures stdout/stderr, enforces timeout, cleans up temp files.
"""
import asyncio
import tempfile
import os
import sys
from typing import Any


class ExecutorAgent:
    def __init__(self, timeout_seconds: int = 15, max_output_bytes: int = 50_000):
        self.timeout_seconds = timeout_seconds
        self.max_output_bytes = max_output_bytes

    async def run_python(self, code: str) -> dict[str, Any]:
        """
        Executes Python code in an isolated temp-file subprocess.
        Enforces timeout and truncates oversized output.
        """
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(code)
            tmp_path = tmp.name

        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, tmp_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(), timeout=self.timeout_seconds
                )
                stdout_str = stdout.decode("utf-8", errors="replace")
                stderr_str = stderr.decode("utf-8", errors="replace")

                # Truncate oversized output
                if len(stdout_str) > self.max_output_bytes:
                    stdout_str = stdout_str[:self.max_output_bytes] + "\n... [truncated]"

                return {
                    "stdout": stdout_str,
                    "stderr": stderr_str,
                    "exit_code": proc.returncode,
                    "timed_out": False,
                    "success": proc.returncode == 0,
                }
            except asyncio.TimeoutError:
                proc.kill()
                await proc.communicate()
                return {
                    "stdout": "",
                    "stderr": f"Execution timed out after {self.timeout_seconds}s.",
                    "exit_code": -1,
                    "timed_out": True,
                    "success": False,
                }
        finally:
            try:
                os.unlink(tmp_path)
            except FileNotFoundError:
                pass

    async def run_and_fix(
        self, code: str, coder_agent=None, max_fix_attempts: int = 2
    ) -> dict[str, Any]:
        """
        Runs code and, if it fails, asks CoderAgent to fix it automatically.
        Requires a CoderAgent instance to be passed in.
        """
        result = await self.run_python(code)

        if result["success"] or coder_agent is None:
            return result

        current_code = code
        for attempt in range(max_fix_attempts):
            fixed = await coder_agent.refine(
                current_code, result["stderr"] or "Code produced non-zero exit."
            )
            current_code = fixed["code"]
            result = await self.run_python(current_code)
            result["fix_attempts"] = attempt + 1
            result["final_code"] = current_code
            if result["success"]:
                break

        return result
