"""
ASSIST OS — Auth Configuration
Delegates directly to `src.core.config.settings` so there is a single canonical
JWT secret (`AUTH_JWT_SECRET`) and algorithm across the entire backend.
"""
from src.core.config import settings


class _AuthSettingsProxy:
    @property
    def JWT_SECRET(self) -> str:
        return settings.AUTH_JWT_SECRET

    @property
    def JWT_ALG(self) -> str:
        return getattr(settings, "AUTH_JWT_ALG", "HS256")


auth_settings = _AuthSettingsProxy()
