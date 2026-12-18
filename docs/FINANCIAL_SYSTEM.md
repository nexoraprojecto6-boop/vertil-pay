# Sistema financeiro

## Ledger de dupla entrada
Contas por carteira: `WALLET_AVAILABLE` e `WALLET_RESERVED` (passivos, saldo = créditos − débitos) e uma conta `PROVIDER_CLEARING` por moeda (ativo, saldo = débitos − créditos). Todo o lançamento tem ≥ 2 entradas, `Σ débitos = Σ créditos`, montantes `Decimal` positivos com 2 casas, mesma moeda da conta. Confirmados são **imutáveis**; correções = lançamento `REVERSAL` (inverte o original; só pode existir um por original). `reference` única impede lançamentos duplicados.

| Operação | Lançamento |
|---|---|
| Depósito confirmado | D clearing / C disponível |
| Levantamento (reserva) | D disponível / C reservado |
| Levantamento concluído | D reservado / C clearing |
| Levantamento recusado/cancelado/falhado | D reservado / C disponível |
| Pagamento interno | D disponível pagador / C disponível destinatário |
| Reversão | entradas invertidas do original |

O saldo nunca é guardado: calcula-se das entradas. Concorrência: bloqueio por carteira (ver ARCHITECTURE.md).

## Fluxos
- **Depósito:** pedido (Idempotency-Key) → referência única → fornecedor → webhook assinado → validação de assinatura/timestamp → deduplicação → valida montante/moeda → lançamento. Depósitos expirados que o fornecedor confirme depois são creditados.
- **Levantamento:** exige identidade `VERIFIED`, IBAN válido (mod-97), limites (mín/máx/diário), saldo; antifraude; aprovação humana se `REVIEW/HOLD` ou valor ≥ `WITHDRAWAL_APPROVAL_THRESHOLD`; histórico em `status_history`.
- **Pagamento:** só entre carteiras VERTIL na mesma moeda (não é transferência bancária). Se o antifraude marcar, fica `PENDING_REVIEW` sem movimentos.
- **Reconciliação** (`POST /admin/reconciliation/run`, tarefa horária): lançamentos equilibrados, ativos = passivos por moeda, sem saldos negativos, reservado = levantamentos em curso, operações concluídas têm lançamento. **Reconciliação com extratos do fornecedor não existe** (depende de fornecedor real).

Limites e taxas estão em variáveis de ambiente (valores por defeito ilustrativos em AOA). Não há comissões nem câmbio.
