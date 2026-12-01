import os

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
    class Settings(BaseSettings):
        model_config = SettingsConfigDict(env_file=".env", extra="ignore")
        POSTGRES_USER: str = "assist"
        POSTGRES_PASSWORD: str = "assist"
        POSTGRES_DB: str = "assist"
        POSTGRES_HOST: str = "postgres"
        POSTGRES_PORT: int = 5432
        REDIS_HOST: str = "redis"
        REDIS_PORT: int = 6379
        REDIS_PASSWORD: str = ""
        STORAGE_ROOT: str = "/tmp/assist-storage"
        API_KEY: str = "changeme"
        ASSIST_UI_KEY: str = "ui-secret-key"
        ASSIST_PANEL_KEY: str = "panel-secret-key"
        ASSIST_ADMIN_KEY: str = "admin-secret-key"
        PROMETHEUS_HMAC_SECRET: str = "prometheus-webhook-secret"
        OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
        MODEL_CONFIG_PATH: str = "model-config.yaml"
        LOG_LEVEL: str = "INFO"
except ImportError:
    class Settings:  # type: ignore[no-redef]
        def __init__(self) -> None:
            self.POSTGRES_USER: str = os.getenv("POSTGRES_USER", "assist")
            self.POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "assist")
            self.POSTGRES_DB: str = os.getenv("POSTGRES_DB", "assist")
            self.POSTGRES_HOST: str = os.getenv("POSTGRES_HOST", "postgres")
            self.POSTGRES_PORT: int = int(os.getenv("POSTGRES_PORT", "5432"))
            self.REDIS_HOST: str = os.getenv("REDIS_HOST", "redis")
            self.REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
            self.REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "")
            self.STORAGE_ROOT: str = os.getenv("STORAGE_ROOT", "/tmp/assist-storage")
            self.API_KEY: str = os.getenv("API_KEY", "changeme")
            self.ASSIST_UI_KEY: str = os.getenv("ASSIST_UI_KEY", "ui-secret-key")
            self.ASSIST_PANEL_KEY: str = os.getenv("ASSIST_PANEL_KEY", "panel-secret-key")
            self.ASSIST_ADMIN_KEY: str = os.getenv("ASSIST_ADMIN_KEY", "admin-secret-key")
            self.PROMETHEUS_HMAC_SECRET: str = os.getenv("PROMETHEUS_HMAC_SECRET", "prometheus-webhook-secret")
            self.OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
            self.MODEL_CONFIG_PATH: str = os.getenv("MODEL_CONFIG_PATH", "model-config.yaml")
            self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

settings = Settings()
