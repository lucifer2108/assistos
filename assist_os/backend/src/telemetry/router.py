"""
ASSIST OS — Telemetry Router (Step 2)
SSE streaming endpoint + Prometheus metrics export.
"""
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from src.telemetry.psutil_exporter import sse_telemetry_stream, _collect_metrics

router = APIRouter(prefix="/telemetry", tags=["Telemetry"])


@router.get("/stream")
async def telemetry_sse():
    """
    Server-Sent Events endpoint. Connect from frontend with:
    const es = new EventSource('http://localhost:8000/telemetry/stream');
    es.onmessage = (e) => { const data = JSON.parse(e.data); }
    """
    return StreamingResponse(
        sse_telemetry_stream(interval=2.0),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.get("/snapshot")
async def telemetry_snapshot():
    """Single-shot metrics snapshot (no streaming)."""
    return _collect_metrics()


@router.get("/prometheus", response_class=__import__("fastapi").responses.PlainTextResponse)
async def prometheus_metrics():
    """
    Prometheus-compatible text exposition format.
    Scrape at: http://localhost:8000/telemetry/prometheus
    """
    m = _collect_metrics()
    lines = [
        "# HELP assist_cpu_percent CPU usage percentage",
        "# TYPE assist_cpu_percent gauge",
        f"assist_cpu_percent {m['cpu']['total']}",
        "# HELP assist_ram_percent RAM usage percentage",
        "# TYPE assist_ram_percent gauge",
        f"assist_ram_percent {m['ram']['percent']}",
        "# HELP assist_disk_percent Disk usage percentage",
        "# TYPE assist_disk_percent gauge",
        f"assist_disk_percent {m['disk']['percent']}",
        "# HELP assist_swap_percent Swap usage percentage",
        "# TYPE assist_swap_percent gauge",
        f"assist_swap_percent {m['swap']['percent']}",
        "# HELP assist_process_count Total running processes",
        "# TYPE assist_process_count gauge",
        f"assist_process_count {m['processes']}",
        "# HELP assist_net_sent_mb Network bytes sent (MB)",
        "# TYPE assist_net_sent_mb counter",
        f"assist_net_sent_mb {m['network']['sent_mb']}",
        "# HELP assist_net_recv_mb Network bytes received (MB)",
        "# TYPE assist_net_recv_mb counter",
        f"assist_net_recv_mb {m['network']['recv_mb']}",
    ]
    return "\n".join(lines) + "\n"
