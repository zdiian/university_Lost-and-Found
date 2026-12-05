import logging
import os
from collections.abc import Callable
from functools import lru_cache
from uuid import uuid4

from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from .schemas import PostPage


PAGE_KEY = "campus:posts:found:pending_claim:page:1:v1"
VERSION_KEY = f"{PAGE_KEY}:version"
TTL_SECONDS = 60
logger = logging.getLogger("uvicorn.error")

# A read that started before invalidation may return its snapshot, but cannot put it back in Redis.
SAVE_IF_CURRENT = """
    if (redis.call('GET', KEYS[1]) or '') == ARGV[1] then
        return redis.call('SET', KEYS[2], ARGV[2], 'EX', ARGV[3])
    end
"""


@lru_cache(maxsize=1)
def redis_client() -> Redis | None:
    url = os.getenv("REDIS_URL")
    if not url:
        return None
    return Redis.from_url(url, socket_connect_timeout=0.3, socket_timeout=0.3, retry=Retry(NoBackoff(), 0))


def read_default_page(load_page: Callable[[], PostPage], request_id: str) -> tuple[PostPage, str]:
    try:
        redis = redis_client()
        if redis is not None:
            cached, version = redis.mget(PAGE_KEY, VERSION_KEY)
            if cached is not None:
                return PostPage.model_validate_json(cached), "HIT"
    except (RedisError, ValueError) as error:
        logger.warning("request_id=%s redis=read_failed error=%s", request_id, type(error).__name__)
        return load_page(), "BYPASS"

    page = load_page()
    if redis is None:
        return page, "BYPASS"
    try:
        redis.eval(SAVE_IF_CURRENT, 2, VERSION_KEY, PAGE_KEY, version or b"", page.model_dump_json(), TTL_SECONDS)
    except RedisError as error:
        logger.warning("request_id=%s redis=write_failed error=%s", request_id, type(error).__name__)
    return page, "MISS"


def invalidate_default_page(request_id: str) -> None:
    try:
        redis = redis_client()
        if redis is not None:
            with redis.pipeline(transaction=True) as pipe:
                pipe.set(VERSION_KEY, uuid4().hex).delete(PAGE_KEY).execute()
    except (RedisError, ValueError) as error:
        logger.warning("request_id=%s redis=invalidate_failed error=%s", request_id, type(error).__name__)
