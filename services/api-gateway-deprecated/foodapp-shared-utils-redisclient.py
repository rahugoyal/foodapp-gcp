import redis
import json
import os


def get_redis_client():
    host = os.environ.get("REDIS_HOST", "localhost")
    port = int(os.environ.get("REDIS_PORT", 6379))
    password = os.environ.get("REDIS_PASSWORD", None)
    use_ssl = os.environ.get("REDIS_SSL", "false").lower() == "true"

    print(f"Redis connecting to {host}:{port} ssl={use_ssl}")

    return redis.Redis(
        host=host,
        port=port,
        db=0,
        password=password,
        ssl=use_ssl,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5
    )
