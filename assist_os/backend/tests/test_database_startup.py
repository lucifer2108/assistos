import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.core.database import get_db, initialize_database
from src.main import app


@pytest.mark.asyncio
async def test_database_initialization_creates_tables_and_supports_registration():
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)

    async def test_get_db():
        async with session_factory() as session:
            yield session

    await initialize_database(test_engine)
    app.dependency_overrides[get_db] = test_get_db
    try:
        async with test_engine.connect() as connection:
            table_names = await connection.run_sync(lambda sync_connection: inspect(sync_connection).get_table_names())
        assert {"user", "post", "repository", "browser_sessions"}.issubset(table_names)

        email = f"assist-{uuid.uuid4()}@example.com"
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            registration = await client.post("/auth/users", json={
                "first_name": "Test Operator",
                "username": f"operator-{uuid.uuid4()}",
                "email": email,
                "password": "secure-test-password",
                "age": 25,
            })
            assert registration.status_code == 201, registration.text

            login = await client.post(
                "/auth/token",
                data={"username": email, "password": "secure-test-password"},
            )
            assert login.status_code == 200, login.text
            assert login.json()["access_token"]
    finally:
        app.dependency_overrides.pop(get_db, None)
        await test_engine.dispose()
