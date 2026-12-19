# Roadmap

**Fase 1 (esta entrega):** backend base — autenticação, utilizadores, RBAC, identidade (arquitetura + MOCK), carteiras, ledger, depósitos, levantamentos, pagamentos internos, antifraude, auditoria, webhooks, workers, Docker, docs.

## Pendente / depende de decisões externas
1. **Executar e corrigir a suite de testes** (escrita, não executada) e validar em PostgreSQL/Docker/CI.
2. Selecionar e integrar **fornecedor de pagamentos/banco** em Angola (adaptador `PaymentProvider`, sandbox, assinatura real dos webhooks, extratos para reconciliação externa).
3. **Fornecedor de identidade** (OCR, face match, liveness; fonte oficial para validade do BI).
4. **Email transacional** (SMTP/serviço) e, opcionalmente, SMS/push.
5. Conformidade: consulta jurídica sobre licenças/regulação (BNA), KYC/AML, proteção de dados (Lei 22/11), política de retenção final, termos de consentimento.
6. Segurança adicional: `pip-audit`, SAST, teste de intrusão, MFA com códigos de recuperação e anti-replay, KMS/Vault, rotação de `SECRET_KEY`, antivírus de uploads.
7. Observabilidade: métricas Prometheus, tracing, alertas; testes de carga em PostgreSQL.
8. Funcionalidades: múltiplas moedas/câmbio, comissões, extratos PDF, limites por nível KYC, disputas completas.

## Fases seguintes (ordem oficial)
2. Frontend Web (**entregue**, ver frontend/README.md) · 3. App Flutter Android/iOS (**escrita, por compilar**, ver mobile/README.md) · 4. Painel administrativo (**entregue**, ver admin/README.md) · 5. Integrações reais · 6. Preparação para produção.
