"""Ponto de entrada FastAPI (application factory)."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.security import Cipher
from app.database.connection import create_db_engine
from app.database.session import create_session_factory
from app.identity.document.storage import EncryptedFileStore
from app.identity.providers.mock import MockIdentityProvider
from app.integrations.registry import build_payment_providers
from app.middleware.rate_limit import RateLimitMiddleware, build_limiter
from app.middleware.request_id import RequestIdMiddleware
from app.middleware.security import SecurityMiddleware
from app.notifications.email import build_email_backend
from app.services.rbac import seed_reference_data


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging("DEBUG" if settings.debug else "INFO")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        with app.state.session_factory() as db:
            seed_reference_data(db, settings)  # idempotente
        yield
        app.state.engine.dispose()

    app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan,
                  docs_url="/docs" if settings.docs_enabled else None,
                  redoc_url=None, openapi_url="/openapi.json" if settings.docs_enabled else None)
    cipher = Cipher(settings)
    engine = create_db_engine(settings)
    app.state.settings, app.state.cipher, app.state.engine = settings, cipher, engine
    app.state.session_factory = create_session_factory(engine)
    app.state.email_backend = build_email_backend(settings)
    app.state.payment_gateways = build_payment_providers(settings)
    if settings.identity_provider != "mock" or not settings.allow_mock_providers:
        raise ValueError("Nenhum fornecedor de identidade real implementado; use IDENTITY_PROVIDER=mock (apenas dev).")
    app.state.identity_provider = MockIdentityProvider()
    app.state.identity_store = EncryptedFileStore(settings.identity_storage_dir, cipher)
    app.state.rate_limiter = build_limiter(settings)

    # Ordem: o último adicionado é o mais externo.
    app.add_middleware(RateLimitMiddleware, settings=settings, limiter=app.state.rate_limiter)
    app.add_middleware(SecurityMiddleware, settings=settings)
    if settings.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                           allow_methods=["GET", "POST", "PATCH", "DELETE"],
                           allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"])
    if settings.allowed_hosts != ["*"]:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
    app.add_middleware(RequestIdMiddleware)

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = None


def get_app() -> FastAPI:  # uvicorn --factory app.main:get_app
    return create_app()
