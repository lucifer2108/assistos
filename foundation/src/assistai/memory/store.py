import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

class MemoryStore:
    """JSON-file memory. Thread-safe (single process) with atomic writes so a crash or a
    concurrent request can never leave a truncated/half-written file."""

    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        if not self.path.exists():
            self._write({})

    def _read(self) -> dict[str, Any]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except json.JSONDecodeError:
            # corrupt file: keep a copy for inspection and start clean instead of crashing every request
            self.path.replace(self.path.with_suffix(".corrupt"))
            return {}

    def _write(self, data: dict[str, Any]) -> None:
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=self.path.name, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp, self.path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            data = self._read()
            data[key] = value
            self._write(data)

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._read().get(key, default)

    def all(self) -> dict[str, Any]:
        with self._lock:
            return self._read()

    # ---- conversation history (per session), used by the agent loop ----

    def append_turn(self, session_id: str, role: str, content: str) -> None:
        with self._lock:
            data = self._read()
            sessions = data.setdefault("sessions", {})
            history = sessions.setdefault(session_id, [])
            history.append({"role": role, "content": content})
            # keep the last 40 turns per session so the memory file doesn't grow unbounded
            sessions[session_id] = history[-40:]
            self._write(data)

    def get_history(self, session_id: str) -> list[dict[str, str]]:
        with self._lock:
            return self._read().get("sessions", {}).get(session_id, [])
