# VERTIL PAY — Backend Foundation V1

Plataforma de serviços financeiros digitais (mercado angolano primeiro). Contém o **backend** (Fase 1, modular monolith FastAPI) o **frontend Web** (Fase 2, React + TypeScript em `frontend/`) e a **app móvel** (Fase 3, Flutter em `mobile/`, ainda não compilada — ver `mobile/README.md`). o **painel administrativo** (Fase 4, React + TypeScript em `admin/`, ver `admin/README.md`).

> **Estado honesto da entrega:** consulte a secção "Estado de verificação" abaixo e `docs/DEVELOPMENT_ROADMAP.md`. Nenhum fornecedor financeiro ou de identidade real está integrado: existem apenas adaptadores **MOCK/SANDBOX** claramente identificados.

## Requisitos
- Docker + Docker Compose (recomendado) **ou** Python 3.12, PostgreSQL 16, Redis 7.

## Arranque rápido (Docker)
```bash
cp backend/.env.example backend/.env      # edite os valores CHANGE_ME
# gerar segredos:
python3 -c "import secrets;print(secrets.token_urlsafe(64))"                                  # SECRET_KEY
python3 -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"     # DATA_ENCRYPTION_KEYS
docker compose up --build
```
- Frontend Web: http://localhost:8080 (ver `frontend/README.md`) · Painel admin: http://localhost:8081 (ver `admin/README.md`)
- API: http://localhost:8000/api/v1/health  · documentação OpenAPI: http://localhost:8000/docs (só fora de produção)
- As migrações Alembic são aplicadas automaticamente no arranque do contentor `backend`.
- Criar administrador: `docker compose exec -e ADMIN_EMAIL=admin@exemplo.ao -e ADMIN_PASSWORD='...' backend python scripts/create_admin.py`

## Desenvolvimento local (sem Docker)
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements/dev.txt
cp .env.example .env     # ajuste DATABASE_URL (PostgreSQL) e segredos
alembic upgrade head
uvicorn app.main:get_app --factory --reload
# worker (opcional): celery -A app.workers.celery_app worker -B --loglevel=INFO
```

## Testes
```bash
cd backend && pytest                # usa SQLite temporário; não precisa de serviços externos
pytest -m load -s                   # teste de carga leve
```
Os testes usam SQLite por conveniência. O comportamento de concorrência/bloqueios e os *triggers* de imutabilidade só se validam em **PostgreSQL** (o CI em `.github/workflows/ci.yml` aplica as migrações num PostgreSQL real).

## Estado de verificação (importante)
- Foram executados apenas 2 testes de fumo durante a criação (saúde da API e registo→confirmação→login→carteira): passaram.
- A suite completa em `backend/tests/` **foi escrita mas ainda não foi executada** (a pedido do utilizador, que irá testar). Podem existir falhas por corrigir.
- Não foram executados: Docker/Compose, PostgreSQL, Redis, Celery, `alembic upgrade` em PostgreSQL (a migração 0001 foi gerada por *autogenerate* sobre SQLite).

## Fornecedores externos em falta
Ver `docs/DEVELOPMENT_ROADMAP.md`: gateway de pagamentos/banco, OCR + comparação facial + liveness, SMTP/email transacional, extratos para reconciliação externa.

## Colocar no GitHub
```bash
unzip VERTIL_PAY_BACKEND_V1.zip && cd vertil-pay
git init -b main && git add . && git status    # confirme que NÃO aparece nenhum .env
git commit -m "feat: backend foundation v1"
# crie o repositório PRIVADO "vertil-pay" no GitHub e depois:
git remote add origin git@github.com:<utilizador>/vertil-pay.git
git push -u origin main
```

## Documentação
`docs/ARCHITECTURE.md`, `SECURITY.md`, `API.md`, `DATABASE.md`, `IDENTITY.md`, `FINANCIAL_SYSTEM.md`, `ANTIFRAUD.md`, `DEPLOYMENT.md`, `DEVELOPMENT_ROADMAP.md` e `CLAUDE.md` (contexto técnico permanente).
