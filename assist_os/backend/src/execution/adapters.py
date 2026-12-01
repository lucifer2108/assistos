"""
ASSIST OS — Execution Adapters (v6.1 Hardened)
Three adapters: Sandbox (Docker/subprocess), Browser (Playwright), Terminal (Read-only diagnostic allowlist).
"""
import asyncio
import os
import sys
import tempfile
import shlex
from typing import Any


class SandboxExecutor:
    """Securely executes arbitrary Python code in an isolated subprocess or Docker container."""

    def __init__(self, timeout: int = 15, use_docker: bool = False):
        self.timeout = timeout
        self.use_docker = use_docker and self._docker_available()

    @staticmethod
    def _docker_available() -> bool:
        return os.system("docker info > /dev/null 2>&1") == 0

    async def run_python(self, code: str) -> dict[str, Any]:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(code)
            tmp = f.name

        try:
            if self.use_docker:
                cmd = [
                    "docker", "run", "--rm", "--network=none",
                    "--memory=256m", "--cpus=0.5",
                    "-v", f"{tmp}:/code.py:ro",
                    "python:3.11-slim", "python", "/code.py",
                ]
            else:
                cmd = [sys.executable, "-I", tmp]

            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), self.timeout)
                return {
                    "stdout": stdout.decode("utf-8", errors="replace")[:10_000],
                    "stderr": stderr.decode("utf-8", errors="replace")[:5_000],
                    "exit_code": proc.returncode,
                    "success": proc.returncode == 0,
                    "timed_out": False,
                    "mode": "docker" if self.use_docker else "subprocess",
                }
            except asyncio.TimeoutError:
                proc.kill()
                return {
                    "stdout": "", "stderr": f"Timed out after {self.timeout}s",
                    "exit_code": -1, "success": False, "timed_out": True,
                }
        finally:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass


class BrowserExecutor:
    """Playwright-based browser automation for web scraping and interaction."""

    def __init__(self):
        self.timeout = 30_000

    async def scrape(self, url: str, selector: str = "body") -> dict[str, Any]:
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return {
                "error": "Playwright not installed. Run: pip install playwright && playwright install chromium",
                "url": url,
            }
        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                page = await browser.new_page()
                await page.set_extra_http_headers({"User-Agent": "Mozilla/5.0 ASSIST-OS/6.1"})
                await page.goto(url, timeout=self.timeout)
                await page.wait_for_load_state("networkidle", timeout=self.timeout)
                text = await page.inner_text(selector)
                title = await page.title()
                await browser.close()
                return {
                    "url": url,
                    "title": title,
                    "content": text[:20_000],
                    "char_count": len(text),
                    "success": True,
                }
        except Exception as e:
            return {"url": url, "error": str(e), "success": False}

    async def screenshot(self, url: str, output_path: str = "/tmp/screenshot.png") -> dict:
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                page = await browser.new_page(viewport={"width": 1280, "height": 720})
                await page.goto(url, timeout=self.timeout)
                await page.screenshot(path=output_path, full_page=True)
                await browser.close()
                return {"path": output_path, "url": url, "success": True}
        except Exception as e:
            return {"error": str(e), "success": False}


class TerminalExecutor:
    """
    Controlled subprocess terminal for host diagnostic commands.
    Strictly restricted to read-only inspection utilities — interpreters, package
    managers, network downloaders, and file mutators (python3, pip, git, curl, wget,
    cp, mv, rm, cat) are excluded from the allowlist.
    """
    ALLOWED_COMMANDS = {
        "ls", "pwd", "echo", "df", "free", "ps", "uptime", "whoami", "uname",
    }

    def __init__(self, timeout: int = 30, working_dir: str | None = None):
        self.timeout = timeout
        self.working_dir = working_dir or os.getcwd()

    _SHELL_META = set(";&|`$<>(){}\n\\")

    def _parse(self, command: str) -> list[str]:
        if any(c in self._SHELL_META for c in command):
            raise ValueError("shell metacharacters are not allowed")
        argv = shlex.split(command)
        if not argv:
            raise ValueError("empty command")
        # Reject path traversal or absolute paths outside working_dir in arguments
        for arg in argv[1:]:
            if ".." in arg or (arg.startswith("/") and not arg.startswith(self.working_dir)):
                raise ValueError(f"disallowed path argument: {arg}")
        return argv

    def _is_allowed(self, command: str) -> bool:
        try:
            argv = self._parse(command)
            first_token = os.path.basename(argv[0])
        except ValueError:
            return False
        return first_token in self.ALLOWED_COMMANDS

    async def run(self, command: str) -> dict[str, Any]:
        if not self._is_allowed(command):
            return {
                "error": "Command rejected: not in the read-only diagnostic allowlist, contains disallowed paths, or contains shell metacharacters.",
                "allowed": sorted(self.ALLOWED_COMMANDS),
                "success": False,
            }
        try:
            argv = self._parse(command)
            if argv[0] == "pwd" and os.name == "nt":
                return {
                    "command": command,
                    "stdout": self.working_dir + os.linesep,
                    "stderr": "",
                    "exit_code": 0,
                    "success": True,
                }

            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.working_dir,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), self.timeout)
            except asyncio.TimeoutError:
                proc.kill()
                raise
            return {
                "command": command,
                "stdout": stdout.decode("utf-8", errors="replace")[:10_000],
                "stderr": stderr.decode("utf-8", errors="replace")[:2_000],
                "exit_code": proc.returncode,
                "success": proc.returncode == 0,
            }
        except asyncio.TimeoutError:
            return {"command": command, "error": f"Timed out after {self.timeout}s", "success": False}
        except Exception as e:
            return {"command": command, "error": str(e), "success": False}
