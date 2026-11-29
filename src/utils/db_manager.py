import logging
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from src.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.database_url, pool_recycle=300, pool_pre_ping=True
)

async_session_factory = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)

logger = logging.getLogger(__name__)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()

        finally:
            await session.rollback()
            await session.close()


async def ensure_database_connection() -> None:
    """
    Ensure that the database connection is established.
    This function can be called at application startup to verify the connection.
    """
    db_details = {
        "host": settings.db_host,
        "port": settings.db_port,
        "database": settings.postgres_db,
    }
    try:
        async with engine.begin():
            logger.info(f"Database connection established:{db_details}")
    except Exception as e:
        logger.error("Failed to establish database connection", exc_info=e)
