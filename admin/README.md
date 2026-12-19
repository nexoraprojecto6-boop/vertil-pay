# VERTIL PAY — Painel administrativo (Fase 4)

React 18 + TypeScript + Vite (mesma base do frontend Web, aplicação **separada** para poder ser exposta só numa rede interna/VPN). Consome as rotas `/api/v1/admin/*`; **toda a autorização é feita pelo backend** (RBAC) — a interface apenas esconde o que a função não pode fazer.

## Funcionalidades
| Ecrã | OPERATOR | ADMIN |
|---|---|---|
| Resumo (filas de trabalho) | ✔ | ✔ |
| Verificações de identidade: ver imagens (acesso auditado), aprovar/rejeitar com motivo | ✔ | ✔ |
| Levantamentos retidos: ver risco/motivo, aprovar, recusar (liberta fundos) | ✔ | ✔ |
| Pagamentos retidos: aprovar/recusar | ✔ | ✔ |
| Reverter pagamento concluído | — | ✔ |
| Alertas de fraude: ver e resolver | ✔ | ✔ |
| Utilizadores: pesquisar/filtrar | ✔ | ✔ |
| Suspender/reativar utilizador, alterar função | — | ✔ |
| Auditoria (filtros por ação/autor) | — | ✔ |
| Reconciliação interna do ledger | — | ✔ |

## Executar
```bash
cd admin && npm install && npm run dev       # http://localhost:5174 (proxy /api → :8000)
npm run build                                # typecheck + build
```
Criar o primeiro administrador: `python backend/scripts/create_admin.py` (ver README principal). Com Docker: `docker compose up --build` → http://localhost:8081 (ligado só a `127.0.0.1`).

## Decisões de segurança
- **Nada é guardado no browser**: access e refresh token só em memória (recarregar a página exige novo login). Sessão termina após `VITE_IDLE_MINUTES` (15) de inatividade.
- Só contas `OPERATOR`/`ADMIN` entram na interface; qualquer outra é desligada de imediato. O backend continua a negar os endpoints a quem não tem permissão.
- Ações sensíveis (recusar, reverter, suspender, aprovar/rejeitar identidade, resolver alerta) exigem **motivo obrigatório**, que fica na auditoria. Aprovar levantamentos/pagamentos pede confirmação.
- Imagens biométricas só são descarregadas ao clicar (cada acesso é registado no backend), mostradas por `blob:` URL e libertadas ao sair; CSP estrita sem scripts inline; `no-store`; `noindex`.
- O backend impede auto-aprovação, auto-revisão e que um admin altere a própria função/estado.
- `nginx.conf` traz um *allowlist* de IP comentado: **ative-o** (VPN/rede interna) antes de produção.

## Alterações ao backend nesta fase
- Novo `GET /api/v1/admin/payments?status=` (não existia listagem de pagamentos para revisão).
- `GET /admin/withdrawals` passou a devolver `AdminWithdrawalOut` (inclui `user_id`, `risk_score`, `review_reason`, `contest_reason`; nunca o destino completo).
- Teste novo (não executado): `backend/tests/integration/test_admin_lists.py`.

## Limitações conhecidas
- Verificado: `tsc` + `vite build`. **Sem testes automáticos e nunca testado contra o backend em execução.**
- **MFA de staff não é imposto pelo backend**: a interface só mostra um aviso. Impor MFA para `OPERATOR/ADMIN` no login é tarefa pendente do backend.
- **Contestações** (`CONTESTED`) são visíveis mas o backend não tem ainda uma ação para reabrir/aprovar um levantamento recusado e contestado; hoje só se resolve o alerta (o utilizador teria de fazer novo pedido).
- Sem “quatro olhos” para montantes altos, sem exportação CSV, sem pesquisa por ID/referência, sem vista de detalhe de utilizador (carteiras/saldos) nem de webhooks/ledger — não há endpoints correspondentes.
- A lista de verificações de identidade pendentes não tem paginação (o backend devolve a lista completa).
- Mensagens e rótulos só em português.
