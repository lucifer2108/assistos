import time
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from app.api.routes import router
from app.api.openai_shim import openai_router
from app.api.openwebui_spec import filtered_openapi
from app.core.config import settings
from app.core.logging import setup_logging, new_request_id

try:
    from prometheus_fastapi_instrumentator import Instrumentator
    _HAS_INSTRUMENTATOR = True
except ImportError:
    Instrumentator = None  # type: ignore
    _HAS_INSTRUMENTATOR = False

setup_logging(settings.LOG_LEVEL)
app = FastAPI(title="ASSIST OS Kernel", version="0.2.0")

if _HAS_INSTRUMENTATOR and Instrumentator is not None:
    Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
else:
    @app.get("/metrics", response_class=PlainTextResponse, include_in_schema=False)
    def fallback_metrics():
        return "# HELP assist_kernel_up Kernel health status\n# TYPE assist_kernel_up gauge\nassist_kernel_up 1\n"

@app.middleware("http")
async def request_id_mw(request: Request, call_next):
    rid = new_request_id()
    t0 = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    response.headers["X-Process-Time"] = f"{time.perf_counter()-t0:.4f}"
    return response

@app.get("/health")
def health():
    return {"status": "ok", "service": "assist-kernel", "version": "0.2.0"}

@app.get("/openapi-tools.json", include_in_schema=False)
def get_openwebui_tools_spec():
    return filtered_openapi(app)

app.include_router(router)
app.include_router(openai_router)
