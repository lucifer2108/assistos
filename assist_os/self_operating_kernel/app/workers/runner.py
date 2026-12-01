import signal
from typing import Any, Callable
from app.workers.queue import DurableJobQueue, default_queue

class WorkerRunner:
    """
    Graceful SIGTERM worker runner: finishes current in-flight job before exiting,
    never dropping or prematurely acking an interrupted job.
    """
    def __init__(self, queue: DurableJobQueue | None = None) -> None:
        self.queue = queue or default_queue
        self.stop_requested = False

    def request_stop(self, *_args: Any) -> None:
        self.stop_requested = True

    def install_signal_handlers(self) -> None:
        signal.signal(signal.SIGTERM, self.request_stop)
        signal.signal(signal.SIGINT, self.request_stop)

    def run_batch(self, handler: Callable[[dict[str, Any]], Any], max_jobs: int = 50) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        count = 0
        while not self.stop_requested and count < max_jobs:
            job = self.queue.process_next(handler)
            if job is None:
                break
            results.append(job)
            count += 1
        return results


def _handle_job(job: dict[str, Any]) -> Any:
    if job["task_name"] == "agent_goal":
        from app.agents import runtime
        return runtime.start(job["payload"]["goal"])
    raise ValueError(f"No handler for task {job['task_name']!r}")

def main() -> None:
    """Entrypoint for `python -m app.workers.runner` (the compose `worker` service)."""
    import time
    runner = WorkerRunner()
    runner.install_signal_handlers()
    while not runner.stop_requested:
        if not runner.run_batch(_handle_job):
            time.sleep(1.0)

if __name__ == "__main__":
    main()
