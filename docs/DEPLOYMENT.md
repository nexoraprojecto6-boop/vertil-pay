# Deployment

1. **VPS Linux** com Docker. Firewall: expor apenas 80/443 (e SSH restrito). PostgreSQL e Redis **nunca** públicos.
2. Copiar `backend/.env.example` → `.env` com segredos reais (fora do Git). Definir `ENVIRONMENT=production`: a app só arranca com `SECRET_KEY` forte, `DATA_ENCRYPTION_KEYS`, `ALLOWED_HOSTS` explícitos, `DEBUG=false`, `ALLOW_MOCK_PROVIDERS=false`, `EMAIL_BACKEND` ≠ console — **o que na prática exige primeiro implementar um fornecedor real de pagamentos, de identidade e de email** (ver roadmap).
3. TLS: Nginx (`infrastructure/nginx/nginx.conf`, referência) com certificados (Let's Encrypt) e, opcionalmente, Cloudflare WAF à frente. Definir `TRUST_PROXY_HEADERS=true` só atrás de proxy confiável.
4. `docker compose up -d --build`; migrações correm no arranque do backend. Para vários *replicas*, correr `alembic upgrade head` como passo único de *release*.
5. Escalar: aumentar `--workers` do uvicorn/replicas atrás do Nginx; Redis é obrigatório para rate limit consistente; um único `celery beat` (o `-B` do compose serve a 1 worker).
6. Operação: backups (ver DATABASE.md), monitorização de `/api/v1/health/ready`, logs JSON (stdout) para agregação, alertas sobre `reconciliation_discrepancies`, rotação das chaves de cifra (acrescentar nova chave à frente em `DATA_ENCRYPTION_KEYS`).
7. Limites de recursos já definidos no compose (CPU/memória). Não há métricas Prometheus nesta versão.
