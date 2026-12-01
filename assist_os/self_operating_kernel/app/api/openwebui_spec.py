from typing import Any
from fastapi import FastAPI

def filtered_openapi(app: FastAPI) -> dict[str, Any]:
    """Exposes only endpoints explicitly tagged `openwebui` to Open WebUI Tool Server."""
    spec = app.openapi()
    filtered_paths: dict[str, Any] = {}
    for path, methods in spec.get("paths", {}).items():
        matching_ops = {
            m: op for m, op in methods.items()
            if isinstance(op, dict) and "openwebui" in op.get("tags", [])
        }
        if matching_ops:
            filtered_paths[path] = matching_ops
    return {
        "openapi": spec.get("openapi", "3.1.0"),
        "info": {"title": "ASSIST OS Curated Tool Server", "version": spec.get("info", {}).get("version", "0.2.0")},
        "paths": filtered_paths,
        # $refs in the kept operations point at #/components/schemas/*; without this they dangle
        "components": spec.get("components", {}),
    }
