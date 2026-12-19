"""Limitação de frequência por IP. Redis quando disponível (multi-processo); caso contrário memória local."""
import threading
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import Settings
from app.core.exceptions import error_body
from app.core.logging import get_logger

log = get_logger(__name__)


class MemoryRateLimiter:
    def __init__(self):
        self._data: dict[str, tuple[float, int]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        now = time.time()
        with self._lock:
            start, count = self._data.get(key, (now, 0))
            if now - start >= window:
                start, count = now, 0
            count += 1
            self._data[key] = (start, count)
            if len(self._data) > 50_000:  # proteção contra crescimento ilimitado
                self._data = {k: v for k, v in self._data.items() if now - v[0] < window}
            return count <= limit, max(1, int(window - (now - start)))


class RedisRateLimiter:
    def __init__(self, url: str):
        import redis
        self.client = redis.Redis.from_url(url, socket_timeout=0.5)
        self.fallback = MemoryRateLimiter()

    def hit(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        try:
            pipe = self.client.pipeline()
            pipe.incr(f"rl:{key}")
            pipe.expire(f"rl:{key}", window, nx=True)
            pipe.ttl(f"rl:{key}")
            count, _, ttl = pipe.execute()
            return int(count) <= limit, max(1, int(ttl))
        except Exception:  # noqa: BLE001 - Redis em baixo: degradar para memória, nunca abrir sem limite
            log.warning("rate_limit_redis_unavailable")
            return self.fallback.hit(key, limit, window)


def build_limiter(settings: Settings):
    return RedisRateLimiter(settings.redis_url) if settings.redis_url else MemoryRateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, settings: Settings, limiter):
        super().__init__(app)
        self.s, self.limiter = settings, limiter

    def _ip(self, request) -> str:
        if self.s.trust_proxy_headers:
            fwd = request.headers.get("x-forwarded-for")
            if fwd:
                return fwd.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    async def dispatch(self, request, call_next):
        path = request.url.path
        if not self.s.rate_limit_enabled or path.endswith("/health") or "/health/" in path:
            return await call_next(request)
        auth = path.startswith(self.s.api_v1_prefix + "/auth")
        limit = self.s.rate_limit_auth_requests if auth else self.s.rate_limit_default_requests
        window = self.s.rate_limit_auth_window_seconds if auth else self.s.rate_limit_default_window_seconds
        allowed, retry = self.limiter.hit(f"{'auth' if auth else 'api'}:{self._ip(request)}", limit, window)
        if not allowed:
            return JSONResponse(error_body("RATE_LIMITED", "Demasiados pedidos. Tente mais tarde."), status_code=429,
                                headers={"Retry-After": str(retry)})
        return await call_next(request)
