# CLAUDE.md — contexto técnico permanente do VERTIL PAY

## Objetivo
Plataforma de serviços financeiros digitais (Angola primeiro): contas, identidade (VERTIL IDENTITY), carteiras/ledger (VERTIL WALLET), segurança/antifraude (VERTIL SECURITY). **Fase 1 = só backend.** Não iniciar frontend/Flutter/admin sem pedido explícito.

## Regras do projeto (do Master Prompt)
- Nunca inventar integrações, URLs, credenciais ou assinaturas de fornecedores; usar apenas adaptadores identificados como MOCK/SANDBOX até existir fornecedor real. Nunca apresentar simulação como real.
- Nunca afirmar que algo foi testado/criado sem verificação. Ser honesto sobre limitações.
- Dinheiro: `Decimal`, nunca `float`. Nunca alterar saldos sem lançamentos no ledger (que são imutáveis; correções por reversão).
- Segredos fora do Git (`.env` ignorado). Logs sem segredos/tokens/biometria.
- Mudanças **mínimas e cirúrgicas**: não substituir funcionalidade concluída por versões simplificadas; preservar compatibilidade da API e das migrações (nunca editar migrações já aplicadas — criar novas).
- Atualizar a documentação em `docs/` e este ficheiro a cada alteração relevante.

## Stack
Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (síncrono), Alembic, PostgreSQL 16, Redis 7, Celery, Argon2id, PyJWT, Fernet, Docker, Nginx. Testes: pytest + httpx (TestClient) sobre SQLite.

## Estrutura (backend/app)
`api/v1/<módulo>/router.py` (rotas finas) · `api/deps.py` (auth/RBAC) · `api/services_di.py` (injeção) · `core/` (config, security, permissions, exceptions, logging, money, constants) · `database/` · `models/` (user, identity, finance, system) · `schemas/` · `repositories/` · `services/` (auth, rbac seed) · `finance/{ledger,wallets,deposits,withdrawals,payments,reconciliation}` · `identity/{document,facial,liveness,providers,review}` · `antifraud/` · `integrations/` · `notifications/` · `audit/` · `middleware/` · `workers/` · `main.py` (`create_app`).

## Convenções
- Serviços fazem `db.commit()` no fim da unidade de trabalho; erros de negócio = `AppError` (envelope `{"error": {...}}`).
- Operações financeiras: `Idempotency-Key`, `LedgerService.lock_wallets()` antes de ler saldos, `reference` única nos lançamentos.
- Recursos de outro utilizador → 404 (não 403). Respostas de auth/registo genéricas (anti-enumeração).
- Novas permissões: acrescentar a `core/permissions.py` (o seed sincroniza no arranque) e proteger a rota com `require_permission`.
- Enums em `core/constants.py`. Modelos novos: importar em `models/__init__.py` e criar migração.

## Estado dos módulos
Implementados: auth (registo, confirmação, login, refresh rotativo, logout, reset/alteração de palavra-passe, sessões, MFA TOTP), utilizadores, RBAC, identidade (com MOCK), carteiras, ledger, depósitos, levantamentos, pagamentos internos, reversões, antifraude, auditoria, webhooks, reconciliação interna, workers Celery, health, middlewares.
Pendentes: fornecedores reais (pagamentos, identidade, email), métricas Prometheus, reconciliação externa, frontend/mobile/admin.

## Testes
Escritos em `backend/tests/{unit,integration,security,load}`. **Estado: só 2 testes de fumo foram executados na criação; o resto nunca foi corrido.** Primeira tarefa da próxima sessão: `cd backend && pip install -r requirements/dev.txt && pytest`, corrigir falhas, validar em PostgreSQL (CI).

## Problemas conhecidos / dívida técnica
- Suite de testes por validar; migração 0001 gerada sobre SQLite e nunca aplicada em PostgreSQL.
- Concorrência validada apenas por desenho (bloqueio por `UPDATE wallets`); testar em PostgreSQL.
- Docker/Compose/Celery não executados. `docker-compose` não inclui Nginx (configuração de referência em `infrastructure/nginx`).
- Em `finance/deposits/service.py` há um import local de `LedgerAccountKind` que deve ser movido para o topo (cosmético).

## Próximas tarefas
Ver `docs/DEVELOPMENT_ROADMAP.md`.
