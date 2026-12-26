
from fastapi import APIRouter, HTTPException
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.infrastructure.database import engine


router = APIRouter(prefix="/health", tags=["Health"])

settings = get_settings()

# Reuse one Redis client and its connection pool.
redis_client = Redis.from_url(
    settings.REDIS_URL,
    decode_responses=True,
)


@router.get("")
def health_check():
    """Check whether the application is running."""
    return {"status": "ok"}


@router.get("/db")
def database_health_check():
    """Check PostgreSQL connectivity."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {"status": "healthy", "service": "postgres"}

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        )


@router.get("/redis")
def redis_health_check():
    """Check Redis connectivity."""
    try:
        redis_client.ping()

        return {"status": "healthy", "service": "redis"}

    except RedisError:
        raise HTTPException(
            status_code=503,
            detail="Redis unavailable",
        )
