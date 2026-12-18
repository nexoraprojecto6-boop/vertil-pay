"""Importar todos os modelos para registar o metadata (Alembic/testes)."""
from app.models.finance import (Deposit, FinancialTransaction, LedgerAccount, LedgerEntry, LedgerTransaction,  # noqa: F401
                                Payment, StatusHistory, Wallet, Withdrawal)
from app.models.identity import IdentityArtifact, IdentityVerification, VerificationReview  # noqa: F401
from app.models.system import (AuditLog, FraudAlert, Notification, ProviderIntegration,  # noqa: F401
                               ReconciliationRun, WebhookEvent)
from app.models.user import OneTimeToken, Permission, RefreshToken, Role, User, UserSession  # noqa: F401
