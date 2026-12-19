"""Celery: tarefas periódicas (expiração de depósitos, retenção de dados de identidade, reconciliação)."""
from celery import Celery

from app.core.config import get_settings

settings = get_settings()
celery_app = Celery("vertil", broker=settings.redis_url or "memory://", include=["app.workers.tasks"])
celery_app.conf.update(
    task_acks_late=True, task_reject_on_worker_lost=True, worker_prefetch_multiplier=1,
    task_time_limit=300, timezone="UTC", broker_connection_retry_on_startup=True,
    beat_schedule={
        "expire-deposits": {"task": "vertil.expire_deposits", "schedule": 900.0},
        "purge-identity-data": {"task": "vertil.purge_identity_data", "schedule": 86400.0},
        "expire-verifications": {"task": "vertil.expire_verifications", "schedule": 86400.0},
        "reconciliation": {"task": "vertil.run_reconciliation", "schedule": 3600.0},
    },
)
