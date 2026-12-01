from dataclasses import dataclass
import os
import secrets

_DEFAULT_DEV_KEY = os.getenv("ASSISTAI_API_KEY") or f"assistos-dev-{secrets.token_hex(12)}"

@dataclass(frozen=True)
class Settings:
    app_name: str = "AssistAI"
    environment: str = "development"
    log_level: str = "INFO"
    memory_path: str = "data/memory.json"

    # Server defaults: loopback-only bind (`127.0.0.1`) and explicit localhost CORS origins
    host: str = "127.0.0.1"
    port: int = 8800
    api_key: str = _DEFAULT_DEV_KEY
    cors_origins: tuple[str, ...] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "https://chat.assist.local",
        "https://control.assist.local",
    )

    # Model backend (Ollama by default; any OpenAI-compatible endpoint works)
    llm_backend: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    default_model: str = "qwen2.5:7b"
    request_timeout_s: float = 120.0

    # Optional fallback OpenAI-compatible backend (Groq/OpenRouter/etc.)
    fallback_base_url: str = ""
    fallback_api_key: str = ""
    fallback_model: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.getenv("ASSISTAI_ENV", "development")
        raw_key = os.getenv("ASSISTAI_API_KEY", "")
        if env.lower() == "production" and raw_key in ("", "assistos-local-key", "changeme"):
            raise RuntimeError("ASSISTAI_API_KEY must be set to a strong secret in production")
        raw_cors = os.getenv("ASSISTAI_CORS_ORIGINS", "")
        cors = tuple(o.strip() for o in raw_cors.split(",") if o.strip()) if raw_cors else cls.cors_origins
        return cls(
            app_name=os.getenv("ASSISTAI_APP_NAME", "AssistAI"),
            environment=env,
            log_level=os.getenv("ASSISTAI_LOG_LEVEL", "INFO").upper(),
            memory_path=os.getenv("ASSISTAI_MEMORY_PATH", "data/memory.json"),
            host=os.getenv("ASSISTAI_HOST", "127.0.0.1"),
            port=int(os.getenv("ASSISTAI_PORT", "8800")),
            api_key=raw_key or _DEFAULT_DEV_KEY,
            cors_origins=cors,
            llm_backend=os.getenv("ASSISTAI_LLM_BACKEND", "ollama"),
            ollama_base_url=os.getenv("ASSISTAI_OLLAMA_BASE_URL", "http://localhost:11434"),
            default_model=os.getenv("ASSISTAI_DEFAULT_MODEL", "qwen2.5:7b"),
            request_timeout_s=float(os.getenv("ASSISTAI_TIMEOUT_S", "120")),
            fallback_base_url=os.getenv("ASSISTAI_FALLBACK_BASE_URL", ""),
            fallback_api_key=os.getenv("ASSISTAI_FALLBACK_API_KEY", ""),
            fallback_model=os.getenv("ASSISTAI_FALLBACK_MODEL", ""),
        )
