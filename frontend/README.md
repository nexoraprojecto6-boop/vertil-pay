# VERTIL PAY — Frontend Web (Fase 2)

React 18 + TypeScript + Vite + React Router. Consome a API `/api/v1` do backend (ver `docs/API.md`). Sem bibliotecas de UI: CSS próprio, responsivo, com tema claro/escuro automático. Textos em português (pt-AO).

## Funcionalidades
Registo, confirmação de email, login (com MFA), recuperação/alteração de palavra-passe · Painel (saldos, movimentos recentes, aviso de identidade) · Carteiras (criar USD/AOA, ID para receber) · Depósito (acompanha o estado) · Levantamentos (pedido, histórico, cancelar, contestar) · Pagamentos entre carteiras · Movimentos (filtros e paginação) · Verificação de identidade (consentimento, upload, submissão) · Conta e segurança (perfil, MFA TOTP, sessões ativas).
**Não inclui** o painel administrativo (fase seguinte): as rotas `/admin` do backend continuam sem interface.

## Executar
```bash
cd frontend
npm install
npm run dev              # http://localhost:5173 — /api é encaminhado para http://localhost:8000
npm run build            # typecheck + build em dist/
```
Com Docker: `docker compose up --build` na raiz → app em http://localhost:8080 (Nginx serve a SPA e faz proxy de `/api` para o backend, mesma origem, sem CORS).

## Decisões de segurança
- Access token **só em memória**; refresh token em `sessionStorage` (limpo ao fechar o separador). É legível por XSS: mitigado com CSP estrita (`nginx.conf`: sem scripts inline), nenhum `dangerouslySetInnerHTML` e nenhum token em URLs. Evolução recomendada: refresh token em cookie `httpOnly` emitido pelo backend.
- Renovação automática do token com *single-flight* (o refresh token roda a cada uso; uma reutilização revoga a sessão no backend).
- Dinheiro sempre como **string** (nunca `number`); validação de entrada `^\d+(\.\d{1,2})?$`.
- `Idempotency-Key` gerada por formulário e renovada quando os dados mudam ou após sucesso (repetir o mesmo envio não duplica a operação).
- Mensagens de erro mostram a referência do pedido (`request_id`) para suporte; o frontend nunca ecoa palavras-passe.
- Validações no cliente são só conveniência: o backend é a autoridade (limites, permissões, identidade).

## Limitações conhecidas
- Compilação verificada (`tsc` + `vite build`); **não há testes automáticos** do frontend nem foi testado contra o backend em execução (o backend também ainda não teve a suite executada).
- Depósitos: o saldo só aparece quando o fornecedor confirma (webhook). Em desenvolvimento use `backend/scripts/simulate_webhook.py`.
- O pedido de depósito não mostra instruções reais de pagamento — depende do fornecedor (hoje só MOCK).
- Lista de moedas (`AOA`, `USD`) está fixa em `src/pages/Wallets.tsx` e deve acompanhar `SUPPORTED_CURRENCIES` do backend.
- Atrás de proxy, defina `TRUST_PROXY_HEADERS=true` no backend, senão o rate limit trata todos os utilizadores como o mesmo IP.
- Sem PWA, sem i18n além de português, sem QR code para MFA (mostra a chave).
