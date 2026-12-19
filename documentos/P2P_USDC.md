# Carteira USDC + P2P (modelo estilo Airtm)

## Princípios
- **Moeda interna única: USDC.** Uma carteira por utilizador (disponível + reservado). Não existem carteiras em moeda local.
- **Câmbio fixo da app** (`fx_rates`): unidades de moeda local por 1 USDC, com margem (`spread_bps`). Serve para mostrar o saldo
  noutra moeda, converter valores e calcular o preço das ordens P2P. Cada ordem guarda a taxa efetiva usada.
- **Parceiros P2P**: candidatam-se, o admin aprova (exige saldo USDC mínimo) e só depois recebem pedidos.

## Fluxo de depósito (BUY_USDC)
1. Utilizador pede X USDC escolhendo moeda e método.
2. A app calcula o valor local, filtra parceiros **ativos, online, com o método, com limites e com USDC livre ≥ X** e envia o
   pedido a todos (notificação + painel do parceiro).
3. O **primeiro que aceitar** fica com a ordem (atribuição atómica) e o seu USDC fica **retido** (escrow).
4. Utilizador paga por fora e marca "paguei"; o parceiro confirma a receção.
5. Ledger: D reservado do parceiro / C disponível do utilizador (USDC − taxa) / C comissão do parceiro / C taxas da plataforma.

## Levantamento (SELL_USDC)
O USDC do utilizador fica retido ao criar; o parceiro que aceitar paga em moeda local e marca "paguei"; o utilizador confirma.

## Estados
OPEN → ASSIGNED → PAID → COMPLETED. Saídas: CANCELLED, EXPIRED (ninguém aceitou), DISPUTED (admin decide RELEASE ou REFUND).
Prazos: `P2P_OFFER_TTL_MINUTES` (aceitação) e `P2P_PAY_DEADLINE_MINUTES` (pagamento). `POST /p2p/admin/expire` aplica os prazos.

## Variáveis de ambiente (todas opcionais; valores por defeito em config.py)
`SUPPORTED_CURRENCIES=["USDC"]`, `DEFAULT_CURRENCY=USDC`, `P2P_PARTNER_MIN_BALANCE_USDC`, `P2P_FEE_BPS`, `P2P_PARTNER_SHARE_PCT`,
`P2P_MIN_ORDER_USDC`, `P2P_MAX_ORDER_USDC`, `P2P_OFFER_TTL_MINUTES`, `P2P_PAY_DEADLINE_MINUTES`, `P2P_REQUIRE_IDENTITY`.

## Endpoints (prefixo /api/v1/p2p)
Utilizador: `GET wallet`, `GET fx/rates`, `GET fx/convert`, `GET payment-methods`, `POST orders`, `GET orders`, `GET orders/{id}`,
`POST orders/{id}/paid|confirm|cancel|dispute`.
Parceiro: `POST partner/apply`, `GET partner/me`, `POST partner/online`, `POST partner/heartbeat`, `POST partner/methods`,
`GET partner/requests`, `GET partner/orders`, `POST partner/orders/{id}/accept`.
Admin: `PUT admin/fx/rates/{moeda}`, `POST admin/payment-methods`, `GET admin/partners`, `POST admin/partners/{id}/approve|reject|suspend`,
`GET admin/disputes`, `POST admin/disputes/{id}/resolve`, `POST admin/expire`.
