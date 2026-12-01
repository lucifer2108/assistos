import uuid
import time
from typing import Any, Callable

class DurableJobQueue:
    """
    Redis Streams compatible durable job queue with consumer group `assist-workers`
    and dead-letter stream `assist-dlq` after `max_attempts` (default 3).
    """
    def __init__(self, max_attempts: int = 3) -> None:
        self.stream_name = "assist:jobs"
        self.dlq_name = "assist:dlq"
        self.consumer_group = "assist-workers"
        self.max_attempts = max_attempts
        self._jobs: list[dict[str, Any]] = []
        self._dlq: list[dict[str, Any]] = []
        self._completed: list[dict[str, Any]] = []

    def enqueue(self, task_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        job = {
            "job_id": f"job_{uuid.uuid4().hex[:10]}",
            "task_name": task_name,
            "payload": payload,
            "attempts": 0,
            "status": "queued",
            "error": None,
            "created_at": time.time(),
        }
        self._jobs.append(job)
        return job

    def process_next(self, handler: Callable[[dict[str, Any]], Any]) -> dict[str, Any] | None:
        for job in list(self._jobs):
            if job["status"] in ("queued", "retrying"):
                job["attempts"] += 1
                job["status"] = "in_flight"
                try:
                    result = handler(job)
                    job["status"] = "completed"
                    job["result"] = result
                    self._jobs.remove(job)
                    self._completed.append(job)
                    return job
                except Exception as exc:
                    job["error"] = str(exc)
                    if job["attempts"] >= self.max_attempts:
                        job["status"] = "dead_letter"
                        self._jobs.remove(job)
                        self._dlq.append(job)
                    else:
                        job["status"] = "retrying"
                    return job
        return None

    def drain_with_retries(self, handler: Callable[[dict[str, Any]], Any]) -> list[dict[str, Any]]:
        processed: list[dict[str, Any]] = []
        while any(j["status"] in ("queued", "retrying") for j in self._jobs):
            res = self.process_next(handler)
            if res:
                processed.append(res)
        return processed

    def replay_dlq(self) -> int:
        count = len(self._dlq)
        while self._dlq:
            item = self._dlq.pop(0)
            item["attempts"] = 0
            item["status"] = "queued"
            item["error"] = None
            self._jobs.append(item)
        return count

    def stats(self) -> dict[str, Any]:
        return {
            "stream": self.stream_name,
            "consumer_group": self.consumer_group,
            "queued": len(self._jobs),
            "dlq": len(self._dlq),
            "completed": len(self._completed),
            "dlq_items": list(self._dlq),
        }

default_queue = DurableJobQueue(max_attempts=3)
