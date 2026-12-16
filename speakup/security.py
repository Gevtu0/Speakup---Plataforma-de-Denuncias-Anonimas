"""Primitive wrappers; no secrets are printed, no passwords are stored in plaintext."""
import hashlib
import hmac
import secrets
import time
from collections import OrderedDict, deque
from threading import Lock

PASSWORD_ITERATIONS = 600_000
DUMMY_SALT = bytes(16)


def token(n=32):
    return secrets.token_urlsafe(n)


def digest(value: str):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def hash_password(password: str):
    salt = secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt}${hashed.hex()}"


def verify_password(password: str, stored: str | None):
    try:
        if stored:
            algorithm, iterations, salt, result = stored.split("$")
            if algorithm != "pbkdf2_sha256" or int(iterations) != PASSWORD_ITERATIONS:
                raise ValueError("unsupported password hash")
            expected = bytes.fromhex(result)
            salt = bytes.fromhex(salt)
        else:
            expected = bytes(32)
            salt = DUMMY_SALT
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
        return bool(stored) and hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


class RateLimiter:
    """Bounded, per-process sliding-window limit; stores ephemeral HMACs, not raw addresses."""
    def __init__(self, capacity=20_000, clock=time.monotonic):
        self._secret = secrets.token_bytes(32)
        self._clock = clock
        self._capacity = capacity
        self._buckets = OrderedDict()
        self._lock = Lock()

    def allow(self, scope, address, limit, window):
        key = hmac.new(self._secret, (scope + "\0" + address).encode(), hashlib.sha256).digest()
        now = self._clock()
        with self._lock:
            # Purge expired buckets opportunistically; at capacity, refuse new buckets if still full.
            bucket = self._buckets.get(key)
            if bucket is None:
                if len(self._buckets) >= self._capacity:
                    for old_key, (timestamps, expiry) in list(self._buckets.items()):
                        if expiry <= now:
                            del self._buckets[old_key]
                if len(self._buckets) >= self._capacity:
                    return False
                bucket = (deque(), now + window)
            times, _ = bucket
            while times and times[0] <= now - window:
                times.popleft()
            if len(times) >= limit:
                return False
            times.append(now)
            self._buckets[key] = (times, now + window)
            self._buckets.move_to_end(key)
            return True
