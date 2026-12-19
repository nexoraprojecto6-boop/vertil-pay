from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.core.security import Cipher
from app.database.connection import create_db_engine
from app.database.session import create_session_factory
from app.finance.deposits.service import DepositService
from app.finance.reconciliation.service import ReconciliationService
from app.identity.document.storage import EncryptedFileStore
from app.identity.providers.mock import MockIdentityProvider
from app.identity.service import IdentityService
from app.integrations.registry import build_payment_providers
from app.workers.celery_app import celery_app

configure_logging()
log = get_logger(__name__)
_settings = get_settings()
_factory = create_session_factory(create_db_engine(_settings))


@celery_app.task(name="vertil.expire_deposits")
def expire_deposits() -> int:
    with _factory() as db:
        n = DepositService(db, _settings, build_payment_providers(_settings)).expire_pending()
    log.info("deposits_expired", extra={"count": n})
    return n


def _identity(db) -> IdentityService:
    cipher = Cipher(_settings)
    return IdentityService(db, _settings, MockIdentityProvider(),
                           EncryptedFileStore(_settings.identity_storage_dir, cipher), cipher)


@celery_app.task(name="vertil.purge_identity_data")
def purge_identity_data() -> int:
    with _factory() as db:
        return _identity(db).purge_expired_data()


@celery_app.task(name="vertil.expire_verifications")
def expire_verifications() -> int:
    with _factory() as db:
        return _identity(db).expire_verifications()


@celery_app.task(name="vertil.run_reconciliation")
def run_reconciliation() -> bool:
    with _factory() as db:
        run = ReconciliationService(db).run(None)
        if not run.ok:
            log.error("reconciliation_discrepancies", extra={"count": len(run.discrepancies)})
        return run.ok
