# Instalar o pacote USDC + P2P

## 1. Copiar os ficheiros
Extraia o zip **na raiz do repositório** (a pasta que tem `backend/`, `front-end/`, `render.yaml`).
Substitui 3 ficheiros existentes: `backend/app/core/config.py`, `backend/app/core/permissions.py`, `backend/app/models/finance.py`.

## 2. Aplicar 4 alterações pequenas
    python backend/scripts/apply_p2p_patches.py
Faz: (a) acrescenta 4 valores aos enums em `core/constants.py`, (b) regista `models/p2p` em `models/__init__.py`,
(c) liga o router P2P ao router da API, (d) chama o seed da conta de taxas. Se alguma linha mostrar `[!]`, faça essa alteração à mão
(o texto da mensagem diz qual) ou cole aqui o ficheiro correspondente.

Sem poder correr Python: em `constants.py` acrescente `PLATFORM_FEES = "PLATFORM_FEES"` a `LedgerAccountKind` e
`P2P_ESCROW_HOLD`, `P2P_ESCROW_RELEASE`, `P2P_SETTLEMENT` (mesmo texto no valor) a `LedgerTxType`.

## 3. Deploy
A migração `0003_usdc_p2p` corre no arranque (o `entrypoint.sh` já corre o alembic).
Base de testes antiga com carteiras em AOA: o mais limpo é apagar e recriar a base no Render.

## 4. Primeiros dados (como admin)
1. `PUT /api/v1/p2p/admin/fx/rates/AOA` com `{"rate": "900", "spread_bps": 100}` (um por moeda; valores seus).
2. `POST /api/v1/p2p/admin/payment-methods` com `{"code":"AO_TRANSFER","name":"Transferência bancária","country":"AO","currency":"AOA"}`.
3. Um parceiro candidata-se (`partner/apply`), tem de ter USDC ≥ mínimo, o admin aprova, o parceiro adiciona o método e fica online.

## Não testado
Este pacote **não foi executado nem testado** (só verificado sintaticamente). Veja os pontos em aberto na resposta do chat.
