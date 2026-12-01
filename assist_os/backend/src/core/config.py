"""
ASSIST OS v6.1 — Unified Core Configuration
Single source of truth for all backend settings, including AUTH_JWT_SECRET and all 20 LLM providers.
"""
import os
import secrets
from enum import StrEnum
from functools import lru_cache

try:
    from dotenv import load_dotenv
    load_dotenv(override=False)
except ImportError:
    pass

class Environment(StrEnum):
    LOCAL = "local"
    STAGING = "staging"
    PRODUCTION = "production"

_EPHEMERAL_LOCAL_JWT_SECRET = os.getenv("AUTH_JWT_SECRET") or secrets.token_hex(32)

try:
    from pydantic import Field, model_validator
    from pydantic_settings import BaseSettings, SettingsConfigDict

    class Settings(BaseSettings):
        model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

        APP_NAME: str = "ASSIST OS"
        APP_VERSION: str = "6.1.0"
        ENVIRONMENT: Environment = Environment.LOCAL

        DATABASE_URL: str = "sqlite+aiosqlite:///./assist_os.db"
        REDIS_URL: str = "redis://localhost:6379"
        CORS_ORIGINS: list[str] = Field(
            default_factory=lambda: [
                "http://localhost:3000",
                "http://127.0.0.1:3000",
                "http://localhost:8000",
                "http://127.0.0.1:8000",
                "http://localhost:8080",
                "http://localhost:8800",
                "https://chat.assist.local",
                "https://control.assist.local",
            ]
        )

        # Single canonical JWT configuration shared with src.auth.config
        AUTH_JWT_SECRET: str = Field(default_factory=lambda: os.getenv("AUTH_JWT_SECRET", "") or _EPHEMERAL_LOCAL_JWT_SECRET)
        AUTH_JWT_ALG: str = "HS256"
        JWT_ALG: str = "HS256"
        VAULT_MASTER_KEY: str = Field(default_factory=lambda: os.getenv("VAULT_MASTER_KEY", "") or _EPHEMERAL_LOCAL_JWT_SECRET)

        @model_validator(mode="after")
        def _validate_secrets(self) -> "Settings":
            if self.ENVIRONMENT in (Environment.STAGING, Environment.PRODUCTION):
                raw_secret = os.getenv("AUTH_JWT_SECRET", "")
                if len(raw_secret) < 32 or "replace-this" in raw_secret:
                    raise ValueError("AUTH_JWT_SECRET must be explicitly set (>= 32 chars) in staging/production")
            if len(self.AUTH_JWT_SECRET) < 32:
                raise ValueError("AUTH_JWT_SECRET must be at least 32 characters long")
            return self

        # Local Runtimes (Ollama + LiteLLM Hub)
        OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
        OLLAMA_HOST: str = "http://127.0.0.1:11434"
        OLLAMA_MODEL: str = "qwen2.5-coder:3b"
        OLLAMA_AUTOCOMPLETE_MODEL: str = "qwen2.5-coder:1.5b"
        OLLAMA_EMBED_MODEL: str = "nomic-embed-text"
        OLLAMA_TIMEOUT: int = 120
        LITELLM_BASE_URL: str = "http://localhost:4000/v1"

        # 20 Free-Tier LLM Providers (from free-llm-providers.env)
        GROQ_API_KEY: str = ""
        GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
        GROQ_MODEL: str = "llama-3.3-70b-versatile"

        GOOGLE_GEMINI_API_KEY: str = ""
        GEMINI_API_KEY: str = ""
        GEMINI_MODEL: str = "gemini-2.5-flash"

        GITHUB_MODELS_API_KEY: str = ""
        GITHUB_TOKEN: str = ""
        GITHUB_MODEL: str = "gpt-4o"

        CEREBRAS_API_KEY: str = ""
        CEREBRAS_BASE_URL: str = "https://api.cerebras.ai/v1"

        NVIDIA_NIM_API_KEY: str = ""
        NVIDIA_NIM_BASE_URL: str = "https://integrate.api.nvidia.com/v1"

        MISTRAL_AI_API_KEY: str = ""
        MISTRAL_AI_BASE_URL: str = "https://api.mistral.ai/v1"

        OPENROUTER_API_KEY: str = ""
        OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
        OPENROUTER_MODEL: str = "meta-llama/llama-3.2-3b-instruct:free"

        TOGETHER_API_KEY: str = ""
        TOGETHER_MODEL: str = "meta-llama/Llama-3.3-70B-Instruct-Turbo"

        COHERE_API_KEY: str = ""
        HUGGING_FACE_API_KEY: str = ""
        HF_API_KEY: str = ""
        CLOUDFLARE_WORKERS_AI_API_KEY: str = ""
        LLM7_IO_API_KEY: str = ""
        Z_AI_API_KEY: str = ""
        KILO_CODE_API_KEY: str = ""
        MODELSCOPE_API_KEY: str = ""
        OVHCLOUD_AI_ENDPOINTS_API_KEY: str = ""
        OLLAMA_CLOUD_API_KEY: str = ""
        OPENCODE_ZEN_API_KEY: str = ""
        AION_LABS_API_KEY: str = ""

        # Gateway / connector / voice keys
        GITHUB_ACCESS_TOKEN: str = ""
        ASSEMBLYAI_API_KEY: str = ""
        ELEVENLABS_API_KEY: str = ""
        ELEVENLABS_VOICE_ID: str = "21m00Tcm4TlvDq8ikWAM"
        WHISPER_MODEL: str = "base"
        SERPAPI_KEY: str = ""
        COINGECKO_DEMO_KEY: str = ""
        COINGECKO_PRO_KEY: str = ""
        OPEN_EXCHANGE_APP_ID: str = ""
        ABSTRACT_EMAIL_KEY: str = ""
        ABSTRACT_PHONE_KEY: str = ""
        ABSTRACT_IP_KEY: str = ""
        UNSPLASH_ACCESS_KEY: str = ""
        SLACK_BOT_TOKEN: str = ""
        MAILCHIMP_API_KEY: str = ""

        # Memory & Storage
        CHROMA_PATH: str = "./chroma_data"
        SHORT_TERM_DB: str = "./memory.db"
        MEMORY_COLLECTION: str = "personal"
        QDRANT_URL: str = "http://localhost:6333"

        # Logging
        LOG_LEVEL: str = "INFO"
        LOG_FILE: str = "./logs/assist_os.log"

        @property
        def is_local(self) -> bool:
            return self.ENVIRONMENT == Environment.LOCAL

        @property
        def available_providers(self) -> list[str]:
            providers = ["ollama"]
            if self.GROQ_API_KEY: providers.insert(0, "groq")
            if self.CEREBRAS_API_KEY: providers.append("cerebras")
            if self.GEMINI_API_KEY or self.GOOGLE_GEMINI_API_KEY: providers.append("gemini")
            if self.GITHUB_TOKEN or self.GITHUB_MODELS_API_KEY: providers.append("github")
            if self.NVIDIA_NIM_API_KEY: providers.append("nvidia_nim")
            if self.MISTRAL_AI_API_KEY: providers.append("mistral")
            if self.OPENROUTER_API_KEY: providers.append("openrouter")
            if self.COHERE_API_KEY: providers.append("cohere")
            if self.HUGGING_FACE_API_KEY or self.HF_API_KEY: providers.append("huggingface")
            if self.LLM7_IO_API_KEY: providers.append("llm7")
            if self.Z_AI_API_KEY: providers.append("z_ai")
            if self.KILO_CODE_API_KEY: providers.append("kilo_code")
            return providers

        @property
        def best_provider(self) -> str:
            return self.available_providers[0]

except ImportError:
    class Settings:  # type: ignore[no-redef]
        def __init__(self) -> None:
            self.APP_NAME = os.getenv("APP_NAME", "ASSIST OS")
            self.APP_VERSION = os.getenv("APP_VERSION", "6.1.0")
            env_str = os.getenv("ENVIRONMENT", "local").lower()
            self.ENVIRONMENT = Environment(env_str) if env_str in ("local", "staging", "production") else Environment.LOCAL
            self.DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./assist_os.db")
            self.REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
            self.CORS_ORIGINS = [
                "http://localhost:3000", "http://127.0.0.1:3000",
                "http://localhost:8000", "http://127.0.0.1:8000",
                "http://localhost:8080", "http://localhost:8800",
            ]
            raw_secret = os.getenv("AUTH_JWT_SECRET", "")
            if self.ENVIRONMENT in (Environment.STAGING, Environment.PRODUCTION):
                if len(raw_secret) < 32 or "replace-this" in raw_secret:
                    raise ValueError("AUTH_JWT_SECRET must be explicitly set (>= 32 chars) in staging/production")
            self.AUTH_JWT_SECRET = raw_secret or _EPHEMERAL_LOCAL_JWT_SECRET
            if len(self.AUTH_JWT_SECRET) < 32:
                raise ValueError("AUTH_JWT_SECRET must be at least 32 characters long")
            self.AUTH_JWT_ALG = os.getenv("AUTH_JWT_ALG", "HS256")
            self.JWT_ALG = self.AUTH_JWT_ALG
            self.VAULT_MASTER_KEY = os.getenv("VAULT_MASTER_KEY", "") or self.AUTH_JWT_SECRET
            self.OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"))
            self.OLLAMA_HOST = os.getenv("OLLAMA_HOST", self.OLLAMA_BASE_URL)
            self.OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b")
            self.OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
            self.GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
            self.LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
            self.LOG_FILE = os.getenv("LOG_FILE", "./logs/assist_os.log")

        def __getattr__(self, name: str):
            if name.isupper():
                return os.getenv(name, "")
            raise AttributeError(name)

        @property
        def available_providers(self) -> list[str]:
            p = ["ollama"]
            if self.GROQ_API_KEY:
                p.insert(0, "groq")
            return p

        @property
        def best_provider(self) -> str:
            return self.available_providers[0]

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
