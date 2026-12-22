import os
import psycopg
import redis

from dotenv import load_dotenv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def get_connection():
    return psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )


def get_redis():
    return redis.Redis(
        host=os.getenv("REDIS_HOST"),
        port=int(os.getenv("REDIS_PORT")),
        decode_responses=True
    )


if __name__ == "__main__":

    with get_connection() as conn:
        result = conn.execute(
            "SELECT current_database();"
        ).fetchone()

        print("PostgreSQL connected:", result[0])

    cache = get_redis()

    print("Redis connected:", cache.ping())