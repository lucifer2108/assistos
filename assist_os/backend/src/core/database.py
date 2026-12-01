"""
ASSIST OS — Core Database
Provides async SQLAlchemy engine/session factory and graceful stub if SQLAlchemy is absent.
"""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./assist_os.db")

try:
    from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
    from sqlalchemy.orm import DeclarativeBase
    from sqlalchemy import MetaData

    POSTGRES_INDEXES_NAMING_CONVENTION = {
        "ix": "%(column_0_label)s_idx",
        "uq": "%(table_name)s_%(column_0_name)s_key",
        "ck": "%(table_name)s_%(constraint_name)s_check",
        "fk": "%(table_name)s_%(column_0_name)s_fkey",
        "pk": "%(table_name)s_pkey",
    }
    metadata = MetaData(naming_convention=POSTGRES_INDEXES_NAMING_CONVENTION)

    class Base(DeclarativeBase):
        metadata = metadata

    try:
        engine = create_async_engine(str(DATABASE_URL), pool_pre_ping=True, echo=False)
        SessionFactory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    except Exception:
        # If asyncpg is not installed yet in a lightweight test env, defer until get_db or conftest override
        engine = None
        SessionFactory = None

    async def initialize_database(database_engine: AsyncEngine | None = None) -> None:
        """Import ORM models and create any missing tables before serving requests."""
        target_engine = database_engine or engine
        if target_engine is None:
            raise RuntimeError("Database engine is unavailable; check DATABASE_URL and database dependencies")

        # Import every ORM model module so its tables are registered on Base.metadata.
        from src.auth import models as auth_models  # noqa: F401
        from src.posts import models as post_models  # noqa: F401
        from src.github import models as github_models  # noqa: F401
        from src.core import sprint_a_models  # noqa: F401

        async with target_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def get_db():
        if SessionFactory is None:
            raise RuntimeError("Database engine not initialized; configure DATABASE_URL or override get_db")
        async with SessionFactory() as session:
            try:
                yield session
            finally:
                await session.close()

except ImportError:
    AsyncEngine = object  # type: ignore[assignment,misc]

    class _DummyMeta:
        async def create_all(self, *a, **kw): pass
        async def drop_all(self, *a, **kw): pass

    class Base:  # type: ignore[no-redef]
        metadata = _DummyMeta()

    AsyncSession = object  # type: ignore
    engine = None
    SessionFactory = None

    async def initialize_database(database_engine=None):
        raise RuntimeError("SQLAlchemy is required to initialize the database")

    async def get_db():
        yield None
