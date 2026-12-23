import json

from redis.exceptions import RedisError

from database.connection import get_redis


def get_cached_prediction(key):

    try:
        cache = get_redis()

        result = cache.get(key)

        if result:
            return json.loads(result)

    except (RedisError, ValueError):
        pass

    return None


def save_prediction(key, result):

    try:
        cache = get_redis()

        cache.setex(
            key,
            300,
            json.dumps(result)
        )

    except RedisError:
        pass