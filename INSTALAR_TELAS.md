# Ecrãs P2P/USDC

Extraia na raiz do repositório (substitui ficheiros existentes). Nada para configurar: o frontend continua a usar `/api/v1` via proxy do Vercel.

## Ficheiros novos
front-end/src: p2p.css, api/p2p.ts, utils/usdc.ts, components/OrderView.tsx, components/OrderForm.tsx,
pages/Activity.tsx, Exchange.tsx, Partner.tsx, Profile.tsx
administrador/src: pages/P2PRates.tsx, P2PPartners.tsx, P2PDisputes.tsx

## Ficheiros substituídos
front-end/src: App.tsx, components/Layout.tsx, pages/Dashboard.tsx, Wallets.tsx, Deposit.tsx, Withdrawals.tsx
administrador/src: App.tsx, components/Layout.tsx, api/admin.ts
backend: app/api/v1/p2p/router.py (aceita POST nas taxas e devolve nomes/dados nas listas do admin)

## Notas
- As páginas Pagar e Movimentos continuam nas rotas /pay e /transactions mas saíram do menu: usam o formatador antigo,
  que pode falhar com o código "USDC". As operações P2P aparecem em "Atividade".
- Verificado com o compilador TypeScript contra stubs dos ficheiros que não vi (ui.tsx, hooks.ts). Não foi executado no browser.
