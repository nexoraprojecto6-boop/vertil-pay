# Arquitetura

**Modular monolith** FastAPI. Um único processo/serviço, módulos com fronteiras claras para poderem ser extraídos no futuro.

```
cliente (Web/Flutter/Admin) → Nginx (TLS) → FastAPI (/api/v1) → serviços → PostgreSQL
                                                   ↘ Redis (rate limit, broker Celery)
                                  Celery worker/beat → tarefas periódicas
```

## Camadas
| Camada | Pasta | Responsabilidade |
|---|---|---|
| API | `app/api/v1/*` | Rotas finas: validação (Pydantic), autenticação/RBAC (`deps.py`), delegam em serviços |
| Serviços | `app/services`, `app/finance/*`, `app/identity/*` | Regras de negócio e transações (commit explícito no fim da unidade de trabalho) |
| Repositórios | `app/repositories` | Consultas reutilizáveis (histórico de estados, feed) |
| Modelos | `app/models` | SQLAlchemy 2 (25 tabelas) |
| Núcleo | `app/core` | Config, segurança, exceções, logs, RBAC, dinheiro (`Decimal`) |
| Integrações | `app/integrations`, `app/identity/providers` | Interfaces + adaptadores MOCK; timeouts/retentativas/circuit breaker |
| Antifraude | `app/antifraud` | Regras, pontuação, alertas |
| Transversal | `app/middleware`, `app/audit`, `app/notifications`, `app/workers` | Request-ID, rate limit, headers, auditoria, email, Celery |

## Decisões
- **SQLAlchemy síncrono** com endpoints `def` (executados em *threadpool*): simplifica transações financeiras e testes. Migrar para async é possível sem alterar as regras de negócio.
- **Commit explícito nos serviços**; a dependência `get_db` só faz rollback/fecho.
- **Bloqueio por carteira**: cada operação financeira começa com `UPDATE wallets SET version=version+1` (ordem determinística de IDs) que serializa operações concorrentes na mesma carteira, em PostgreSQL e SQLite. `version` não é um saldo.
- **Saldo sempre derivado** das entradas do ledger (nunca guardado).
- Fornecedores escolhidos por configuração (`PAYMENT_PROVIDER`), embrulhados em `ProviderGateway`.

## Fluxo de um levantamento
`POST /withdrawals` → idempotência → identidade VERIFIED → limites → bloqueio da carteira → saldo → reserva no ledger → antifraude → (aprovação humana **ou** envio ao fornecedor) → webhook `payout.completed|failed` → liquidação/libertação no ledger.
