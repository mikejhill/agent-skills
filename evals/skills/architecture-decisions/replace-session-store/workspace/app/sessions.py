import redis

STORE = redis.Redis(host="sessions")
TTL_SECONDS = 24 * 3600


def load(session_id):
    return STORE.get(f"session:{session_id}")


def save(session_id, data):
    STORE.set(f"session:{session_id}", data, ex=TTL_SECONDS)
