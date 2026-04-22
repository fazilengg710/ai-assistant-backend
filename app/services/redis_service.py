"""
Redis service for OTP storage, session caching, and rate limiting.
"""
import redis.asyncio as aioredis
from app.core.config import settings
import structlog

logger = structlog.get_logger()

_redis: aioredis.Redis = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis


async def cache_otp(key: str, otp: str, ttl_seconds: int = 300):
    """Store OTP in Redis with TTL."""
    try:
        r = await get_redis()
        await r.setex(f"otp:{key}", ttl_seconds, otp)
    except Exception as e:
        logger.error("redis_cache_otp_failed", key=key, error=str(e))


async def verify_cached_otp(key: str, otp: str) -> bool:
    """Verify OTP and delete it after successful verification."""
    try:
        r = await get_redis()
        stored = await r.get(f"otp:{key}")
        if stored and stored == otp:
            await r.delete(f"otp:{key}")
            return True
        return False
    except Exception as e:
        logger.error("redis_verify_otp_failed", key=key, error=str(e))
        return False


async def set_cache(key: str, value: str, ttl_seconds: int = 3600):
    try:
        r = await get_redis()
        await r.setex(key, ttl_seconds, value)
    except Exception as e:
        logger.error("redis_set_failed", key=key, error=str(e))


async def get_cache(key: str) -> str | None:
    try:
        r = await get_redis()
        return await r.get(key)
    except Exception:
        return None


async def delete_cache(key: str):
    try:
        r = await get_redis()
        await r.delete(key)
    except Exception:
        pass


async def increment_counter(key: str, ttl_seconds: int = 3600) -> int:
    """Atomic counter for rate limiting."""
    try:
        r = await get_redis()
        pipe = r.pipeline()
        await pipe.incr(key)
        await pipe.expire(key, ttl_seconds)
        results = await pipe.execute()
        return results[0]
    except Exception:
        return 0
