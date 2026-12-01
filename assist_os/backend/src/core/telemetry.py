"""
ASSIST OS — Real-Time SSE Telemetry Engine (v3.0)
Replaces HTTP polling with a persistent Server-Sent Events stream.

Broadcasts: CPU per-core, RAM, swap, disk I/O, network throughput.
Conforms to SSE spec: data: {json}\n\n format with keep-alive pings.
"""
import asyncio
import json
import time
import psutil
from typing import AsyncGenerator

# Sampling interval in seconds
TELEMETRY_INTERVAL: float = 2.0

# Network baseline — captured at startup to calculate deltas
_net_baseline: dict = {}
_net_last_time: float = 0.0


def _capture_net_baseline() -> None:
    global _net_baseline, _net_last_time
    counters = psutil.net_io_counters()
    _net_baseline = {"bytes_sent": counters.bytes_sent, "bytes_recv": counters.bytes_recv}
    _net_last_time = time.monotonic()


def _get_net_throughput() -> dict:
    """Returns current network throughput in KB/s since last call."""
    global _net_baseline, _net_last_time
    now = time.monotonic()
    elapsed = now - _net_last_time or 1.0
    counters = psutil.net_io_counters()

    sent_kbps = round((counters.bytes_sent - _net_baseline["bytes_sent"]) / elapsed / 1024, 2)
    recv_kbps = round((counters.bytes_recv - _net_baseline["bytes_recv"]) / elapsed / 1024, 2)

    _net_baseline = {"bytes_sent": counters.bytes_sent, "bytes_recv": counters.bytes_recv}
    _net_last_time = now
    return {"tx_kbps": sent_kbps, "rx_kbps": recv_kbps}


def collect_telemetry() -> dict:
    """
    Deep hardware snapshot via psutil.
    Returns structured dict covering CPU, RAM, swap, disk, and network.
    """
    # CPU — per logical core saturation
    per_core = psutil.cpu_percent(interval=None, percpu=True)
    cpu_avg = round(sum(per_core) / len(per_core), 1)

    # RAM
    ram = psutil.virtual_memory()

    # Swap — thrashing indicator
    swap = psutil.swap_memory()

    # Disk
    disk = psutil.disk_usage("/")
    try:
        disk_io = psutil.disk_io_counters()
        disk_read_mb = round(disk_io.read_bytes / (1024**2), 1)
        disk_write_mb = round(disk_io.write_bytes / (1024**2), 1)
    except Exception:
        disk_read_mb = disk_write_mb = 0.0

    # Network throughput
    net = _get_net_throughput()

    # Process count
    proc_count = len(psutil.pids())

    return {
        "ts": round(time.time() * 1000),  # epoch ms for frontend charting
        "cpu": {
            "avg": cpu_avg,
            "cores": per_core,
            "count": len(per_core),
        },
        "ram": {
            "percent": ram.percent,
            "used_gb": round(ram.used / (1024**3), 2),
            "total_gb": round(ram.total / (1024**3), 2),
            "available_gb": round(ram.available / (1024**3), 2),
        },
        "swap": {
            "percent": swap.percent,
            "used_gb": round(swap.used / (1024**3), 2),
            "total_gb": round(swap.total / (1024**3), 2),
            "warning": swap.percent > 50,
        },
        "disk": {
            "percent": disk.percent,
            "free_gb": round(disk.free / (1024**3), 1),
            "total_gb": round(disk.total / (1024**3), 1),
            "read_mb_total": disk_read_mb,
            "write_mb_total": disk_write_mb,
        },
        "network": net,
        "processes": proc_count,
        "status": "online",
    }


async def telemetry_event_stream() -> AsyncGenerator[str, None]:
    """
    Async SSE generator. Yields metric payloads formatted per SSE spec.
    Sends a keep-alive comment every 15 seconds to prevent proxy timeouts.
    """
    _capture_net_baseline()
    tick = 0

    while True:
        try:
            payload = collect_telemetry()
            yield f"data: {json.dumps(payload)}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'status': 'error', 'detail': str(exc)})}\n\n"

        tick += 1
        # Keep-alive ping every 15s (7–8 intervals at 2s each)
        if tick % 8 == 0:
            yield ": keep-alive\n\n"

        await asyncio.sleep(TELEMETRY_INTERVAL)
