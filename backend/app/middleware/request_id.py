import re
import uuid

from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import request_id_ctx

_SAFE = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        incoming = request.headers.get("x-request-id", "")
        rid = incoming if _SAFE.match(incoming) else uuid.uuid4().hex  # nunca reflete valores arbitrários
        token = request_id_ctx.set(rid)
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)
        response.headers["X-Request-ID"] = rid
        return response
