"""Shared test fixtures for the ASSIST OS API."""
import os
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Authentication tests intentionally use the in-memory fallback, so they do not
# require a running PostgreSQL service.
os.environ.setdefault("AUTH_JWT_SECRET", "test-only-secret-not-for-production-0123456789abcdef")

from src.main import app
from src.core.database import get_db


async def _no_database():
    yield None


@pytest_asyncio.fixture
async def client():
    app.dependency_overrides[get_db] = _no_database
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
