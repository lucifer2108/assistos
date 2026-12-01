import json
import logging
import uuid
import contextvars

request_id_var = contextvars.ContextVar("request_id", default="-")
trace_id_var = contextvars.ContextVar("trace_id", default="-")

class JsonFormatter(logging.Formatter):
    """Real JSON (quotes/newlines in messages are escaped) with request/trace correlation ids."""
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "name": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
            "trace_id": trace_id_var.get(),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload)

def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)

def new_request_id() -> str:
    rid = uuid.uuid4().hex[:16]
    request_id_var.set(rid)
    return rid

def new_trace_id() -> str:
    tid = uuid.uuid4().hex[:32]
    trace_id_var.set(tid)
    return tid
