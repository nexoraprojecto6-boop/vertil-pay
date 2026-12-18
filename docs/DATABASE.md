# Base de dados (PostgreSQL 16)

Migrações: `backend/migrations` (Alembic). `0001` esquema completo (gerada por autogenerate), `0002` *triggers* de imutabilidade do ledger (só PostgreSQL). Comandos: `alembic upgrade head`, `alembic downgrade -1`.

| Grupo | Tabelas |
|---|---|
| Acesso | `users`, `roles`, `permissions`, `role_permissions`, `user_sessions`, `refresh_tokens`, `one_time_tokens` |
| Identidade | `identity_verifications`, `identity_documents` (metadados; ficheiros cifrados fora da BD), `verification_reviews` |
| Financeiro | `wallets`, `ledger_accounts`, `ledger_transactions`, `ledger_entries`, `deposits`, `withdrawals`, `payments`, `financial_transactions`, `status_history` |
| Sistema | `provider_integrations`, `webhook_events`, `fraud_alerts`, `audit_logs`, `notifications`, `reconciliation_runs` |

Relações principais: `users 1─N wallets` (único `user_id+currency`) · `wallets 1─2 ledger_accounts` (disponível/reservado) · `ledger_transactions 1─N ledger_entries` · `deposits/withdrawals/payments → wallets` · `financial_transactions` (feed) referencia a operação e o lançamento.

Integridade: PK UUID, FKs, `CHECK amount > 0`, `CHECK payer != payee`, únicos em `reference`, `(user_id, idempotency_key)`, `(provider, event_id)`, `reverses_id`. Dinheiro: `NUMERIC(20,4)` (o sistema usa 2 casas). Datas: sempre UTC com fuso.

Índices relevantes: `ledger_entries(account_id, created_at)`, `financial_transactions(wallet_id, created_at)`, `audit_logs(entity_type, entity_id)`, `withdrawals(destination_fingerprint)`.

## Backups (estratégia a implementar na infraestrutura)
- `pg_dump` lógico diário + WAL archiving (PITR) com retenção ≥ 30 dias; cópias cifradas e fora do servidor.
- Os ficheiros de identidade (volume `identity_data`) têm cópia **cifrada separada** e seguem a política de retenção (`IDENTITY_RETENTION_DAYS`).
- Teste de restauro mensal. Nada disto está automatizado nesta entrega.
