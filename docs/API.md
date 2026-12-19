# API `/api/v1`

Autenticação: `Authorization: Bearer <access_token>`. Erros: `{"error": {"code","message","details","request_id"}}`. Listas: `{"items","total","page","page_size","pages"}` (`?page=&page_size=` até 100). Valores monetários são `Decimal` serializados como **string**. Operações financeiras exigem o cabeçalho **`Idempotency-Key`** (8–128 caracteres). Documentação interativa: `/docs`.

| Método | Rota | Auth | Notas |
|---|---|---|---|
| GET | `/health`, `/health/ready` | — | liveness / BD (+Redis) |
| POST | `/auth/register` | — | 202 genérico; envia token de confirmação |
| POST | `/auth/verify-email` | — | cria a carteira por defeito |
| POST | `/auth/login` | — | `mfa_code` se MFA ativo |
| POST | `/auth/refresh` | — | rotação; reutilização revoga a sessão |
| POST | `/auth/logout` | ✔ | |
| POST | `/auth/password/forgot` `/reset` | — | 202 genérico |
| POST | `/auth/password/change` | ✔ | revoga as outras sessões |
| POST | `/auth/mfa/setup` `/mfa/enable` | ✔ | TOTP |
| GET/PATCH | `/users/me` | ✔ | |
| GET/DELETE | `/users/me/sessions[/{id}]` | ✔ | |
| GET | `/users/{id}` | ✔ | próprio ou `users:read_any`, senão 404 |
| GET | `/identity/status` | ✔ | |
| POST | `/identity/consent` `/documents` `/submit` | ✔ | `documents`: multipart (`kind`, `document_type`, `file`) |
| POST/GET | `/wallets`, `/wallets/{id}` | ✔ | saldos derivados do ledger |
| POST/GET | `/deposits`, `/deposits/{id}` | ✔ | Idempotency-Key |
| POST/GET | `/withdrawals`, `/{id}`; POST `/{id}/cancel`, `/{id}/contest` | ✔ | exige identidade VERIFIED |
| POST/GET | `/payments`, `/payments/{id}` | ✔ | entre carteiras VERTIL, mesma moeda |
| GET | `/transactions` | ✔ | filtros `wallet_id,type,status,date_from,date_to` |
| POST | `/webhooks/{provider}` | assinatura HMAC | idempotente |
| GET | `/admin/users`; PATCH `/admin/users/{id}/status|role` | RBAC | |
| GET | `/admin/identity/pending`; POST `/admin/identity/{id}/review`; GET `.../artifacts/{aid}` | `identity:review` | acesso a imagens auditado |
| GET | `/admin/payments?status=` | `payments:review` | lista para revisão (novo na Fase 4) |
| GET | `/admin/withdrawals`; POST `/admin/withdrawals/{id}/approve|reject` | `withdrawals:review` | |
| POST | `/admin/payments/{id}/approve|reject` / `/reverse` | `payments:review` / `payments:reverse` | |
| GET/POST | `/admin/fraud-alerts`, `/{id}/resolve` | `fraud:*` | |
| GET | `/admin/audit-logs` | `audit:read` | |
| POST | `/admin/reconciliation/run` | `reconciliation:run` | |

Estados — Levantamento: `PENDING_REVIEW → PROCESSING → COMPLETED | FAILED`, ou `REJECTED/CANCELLED`. Depósito: `PENDING → COMPLETED | FAILED | EXPIRED`. Pagamento: `PENDING_REVIEW → COMPLETED → REVERSED`, ou `REJECTED/FAILED`.

Webhook MOCK (corpo JSON): `{"event_id","type":"deposit.completed|deposit.failed|payout.completed|payout.failed","reference","amount","currency"}` com cabeçalhos `X-Vertil-Timestamp` e `X-Vertil-Signature` (`scripts/simulate_webhook.py`).
