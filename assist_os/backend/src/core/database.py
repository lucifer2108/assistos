"""
ASSIST OS — Core Database
Provides async SQLAlchemy engine/session factory and graceful stub if SQLAlchemy is absent.
"""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/assist_os")

try:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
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

    async def get_db():
        if SessionFactory is None:
            raise RuntimeError("Database engine not initialized; configure DATABASE_URL or override get_db")
        async with SessionFactory() as session:
            try:
                yield session
            finally:
                await session.close()

except ImportError:
    class _DummyMeta:
        async def create_all(self, *a, **kw): pass
        async def drop_all(self, *a, **kw): pass

    class Base:  # type: ignore[no-redef]
        metadata = _DummyMeta()

    AsyncSession = object  # type: ignore
    engine = None
    SessionFactory = None

    async def get_db():
        yield None
