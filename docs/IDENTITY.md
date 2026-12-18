# VERTIL IDENTITY

Fluxo: `POST /identity/consent` → `POST /identity/documents` (frente + selfie obrigatórias; verso e liveness opcionais) → `POST /identity/submit` → análise pelo fornecedor → `VERIFIED | REJECTED | NEEDS_REVIEW` → revisão manual por operador (`/admin/identity/...`).

Estados: `NOT_STARTED, PENDING, PROCESSING, VERIFIED, REJECTED, NEEDS_REVIEW, EXPIRED`.

## Regras aplicadas pelo serviço (independentes do fornecedor)
- Consentimento explícito e versionado antes de qualquer recolha.
- Imagens: JPEG/PNG detetados por bytes, ≤ 5 MB, lado mínimo 400 px.
- Comparação nome do documento vs. nome da conta (tolerante a acentos/ordem); divergência → `NEEDS_REVIEW`.
- Documento expirado → `REJECTED`. Pontuação facial baixa ou liveness falhado → **revisão humana** (nunca rejeição automática apenas biométrica). Falha do fornecedor → `NEEDS_REVIEW` com flag `PROVIDER_FAILURE`.
- Validade da verificação (`IDENTITY_VALIDITY_DAYS`, 730) → tarefa passa a `EXPIRED`.
- Revisor não pode rever a própria verificação; cada acesso a imagens fica em `audit_logs`.

## Proteção de dados biométricos
Ficheiros cifrados (Fernet) num diretório/volume separado, nome aleatório; só metadados na BD; dados extraídos cifrados. **Retenção:** `IDENTITY_RETENTION_DAYS` (90) após a decisão → tarefa Celery `purge_identity_data` apaga ficheiros e dados extraídos (verificações em revisão nunca são apagadas).

## O que NÃO existe
O adaptador `MockIdentityProvider` **não faz OCR, comparação facial nem liveness**: devolve sempre `NEEDS_REVIEW`. A confirmação oficial de autenticidade do BI/passaporte exige um fornecedor/fonte oficial autorizado, ainda por escolher. Para integrar: implementar `IdentityProvider.analyze()` em `app/identity/providers/` e registá-lo em `app/main.py`.
