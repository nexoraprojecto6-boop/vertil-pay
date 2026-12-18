"""Cabeçalhos de segurança e limite de tamanho do corpo."""
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import Settings
from app.core.exceptions import error_body


class SecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, settings: Settings):
        super().__init__(app)
        self.settings = settings

    async def dispatch(self, request, call_next):
        length = request.headers.get("content-length")
        limit = (self.settings.max_upload_bytes + 65536 if request.url.path.startswith(
            self.settings.api_v1_prefix + "/identity/documents") else self.settings.max_request_body_bytes)
        if length and length.isdigit() and int(length) > limit:
            return JSONResponse(error_body("PAYLOAD_TOO_LARGE", "Corpo do pedido demasiado grande."), status_code=413)
        response = await call_next(request)
        h = response.headers
        h["X-Content-Type-Options"] = "nosniff"
        h["X-Frame-Options"] = "DENY"
        h["Referrer-Policy"] = "no-referrer"
        h["Cache-Control"] = "no-store"
        if not (self.settings.docs_enabled and request.url.path in ("/docs", "/redoc")):
            h["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if self.settings.is_production:
            h["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        return response
