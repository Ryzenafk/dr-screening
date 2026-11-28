"""Login check against Supabase Auth, and a small in-memory rate limiter.

Login checking is switched on when SUPABASE_URL and SUPABASE_ANON_KEY are set (or REQUIRE_AUTH=1).
With neither set (local development) the check is skipped and a warning is logged at start-up.
Uses only the standard library.
"""
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque

log = logging.getLogger("drishti.security")


class AuthError(Exception):
    """Missing, invalid or expired login token."""


class AuthUnavailable(Exception):
    """The login service could not be reached."""


def _url() -> str:
    return os.getenv("SUPABASE_URL", "").rstrip("/")


def _key() -> str:
    return os.getenv("SUPABASE_ANON_KEY", "")


def auth_required() -> bool:
    return os.getenv("REQUIRE_AUTH", "").lower() in ("1", "true", "yes")


def auth_enabled() -> bool:
    return auth_required() or bool(_url() and _key())


def check_config() -> None:
    if auth_required() and not (_url() and _key()):
        raise RuntimeError("REQUIRE_AUTH is set but SUPABASE_URL or SUPABASE_ANON_KEY is missing.")
    if not auth_enabled():
        log.warning("Login checking is OFF (SUPABASE_URL / SUPABASE_ANON_KEY not set). Do not deploy like this.")


_cache = {}          # token -> (user id, expiry time)
_cache_lock = threading.Lock()
CACHE_SECONDS = 60


def verify_token(token: str) -> str:
    """Ask Supabase who this token belongs to. Returns the user id. Results are cached for a minute."""
    now = time.time()
    with _cache_lock:
        hit = _cache.get(token)
        if hit and hit[1] > now:
            return hit[0]
    req = urllib.request.Request(_url() + "/auth/v1/user", headers={"Authorization": "Bearer " + token, "apikey": _key()})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            user = json.load(resp)
    except urllib.error.HTTPError as err:
        if err.code in (401, 403):
            raise AuthError("invalid token")
        raise AuthUnavailable(str(err))
    except (urllib.error.URLError, TimeoutError, ValueError) as err:
        raise AuthUnavailable(str(err))
    uid = user.get("id")
    if not uid:
        raise AuthError("no user")
    with _cache_lock:
        if len(_cache) > 1000:
            _cache.clear()
        _cache[token] = (uid, now + CACHE_SECONDS)
    return uid


def authenticate(auth_header):
    """Return the user id, or None when login checking is off. Raises AuthError / AuthUnavailable."""
    if not auth_enabled():
        return None
    if not auth_header or not auth_header.lower().startswith("bearer "):
        raise AuthError("missing token")
    token = auth_header[7:].strip()
    if not token:
        raise AuthError("empty token")
    return verify_token(token)


class RateLimiter:
    """Allow at most `limit` calls per `window` seconds for each key (sliding window)."""

    def __init__(self, limit: int = 20, window: int = 60) -> None:
        self.limit, self.window = limit, window
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str):
        """Record a call. Returns None if allowed, otherwise the number of seconds to wait."""
        now = time.time()
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= now - self.window:
                q.popleft()
            if len(q) >= self.limit:
                return max(1, int(q[0] + self.window - now) + 1)
            q.append(now)
            if len(self._hits) > 5000:
                for k in [k for k, v in self._hits.items() if not v]:
                    del self._hits[k]
            return None
