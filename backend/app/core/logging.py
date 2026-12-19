"""Logs estruturados (JSON) com redação automática de segredos e request_id."""
import contextvars
import json
import logging
import re
import sys
from datetime import UTC, datetime
from typing import Any

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

SENSITIVE_KEY_PARTS = ("password", "passwd", "secret", "token", "authorization", "api_key", "apikey",
                       "private_key", "cookie", "iban", "account_number", "totp", "mfa_code", "otp")
_KV = re.compile(r"(?i)((?:password|passwd|secret|token|authorization|api[_-]?key|private[_-]?key)"
                 r"[\"']?\s*[:=]\s*[\"']?)(?:Bearer\s+)?([^\s\"',}&]+)")
_JWT = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")
REDACTED = "[REDACTED]"


def redact_text(text: str) -> str:
    text = _JWT.sub(REDACTED, text)
    return _KV.sub(lambda m: m.group(1) + REDACTED, text)


def redact_data(value: Any) -> Any:
    """Redige recursivamente valores cujas chaves sejam sensíveis."""
    if isinstance(value, dict):
        return {k: (REDACTED if any(p in str(k).lower() for p in SENSITIVE_KEY_PARTS) else redact_data(v))
                for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_data(v) for v in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


_STD = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {"message", "asctime", "taskName"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {"ts": datetime.now(UTC).isoformat(), "level": record.levelname,
                   "logger": record.name, "message": redact_text(record.getMessage()),
                   "request_id": request_id_ctx.get()}
        for k, v in record.__dict__.items():
            if k not in _STD:
                payload[k] = redact_data(v)
        if record.exc_info:
            payload["exception"] = redact_text(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
