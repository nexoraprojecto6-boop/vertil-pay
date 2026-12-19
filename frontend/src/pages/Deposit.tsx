import { useEffect, useState, type FormEvent } from "react";
import { DepositApi, WalletApi } from "../api/endpoints";
import type { Deposit } from "../api/types";
import { Alert, Badge, Card, Input, Loading, WalletSelect } from "../components/ui";
import { useAction, useLoad } from "../utils/hooks";
import { formatDate, formatMoney, newIdempotencyKey, parseAmountInput } from "../utils/money";

export function DepositPage() {
  const wallets = useLoad(() => WalletApi.list());
  const [walletId, setWalletId] = useState("");
  const [amount, setAmount] = useState("");
  const [key, setKey] = useState(newIdempotencyKey);
  const [deposit, setDeposit] = useState<Deposit | null>(null);
  const a = useAction();
  const wid = walletId || wallets.data?.[0]?.id || "";

  useEffect(() => {  // acompanha o estado enquanto estiver pendente
    if (!deposit || deposit.status !== "PENDING") return;
    const t = setInterval(() => { DepositApi.get(deposit.id).then(setDeposit).catch(() => undefined); }, 5000);
    return () => clearInterval(t);
  }, [deposit]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const value = parseAmountInput(amount);
    if (!value) return;
    const d = await a.run(() => DepositApi.create({ wallet_id: wid, amount: value }, key));
    if (d) { setDeposit(d); setAmount(""); setKey(newIdempotencyKey()); }
  }
  const invalid = amount !== "" && parseAmountInput(amount) === null;

  if (wallets.loading) return <Loading />;
  return (
    <>
      <h1>Depositar</h1>
      {wallets.error && <Alert kind="error">{wallets.error}</Alert>}
      <Card>
        <form onSubmit={submit}>
          {a.error && <Alert kind="error">{a.error}</Alert>}
          <WalletSelect wallets={wallets.data ?? []} value={wid} onChange={(v) => { setWalletId(v); setKey(newIdempotencyKey()); }} />
          <Input label="Montante" inputMode="decimal" value={amount} placeholder="0,00"
            onChange={(e) => { setAmount(e.target.value); setKey(newIdempotencyKey()); }}
            hint={invalid ? "Introduza um valor positivo com até 2 casas decimais." : undefined} required />
          <button disabled={a.busy || invalid || !wid}>{a.busy ? "A criar…" : "Criar depósito"}</button>
        </form>
      </Card>
      {deposit && (
        <Card title="Pedido de depósito">
          <p>Referência: <b className="mono">{deposit.reference}</b></p>
          <p>Montante: {formatMoney(deposit.amount, deposit.currency)} · Estado: <Badge status={deposit.status} /></p>
          <p className="muted">Válido até {formatDate(deposit.expires_at)}</p>
          {deposit.instructions.simulated === true && (
            <Alert kind="warn">Ambiente de SIMULAÇÃO (fornecedor MOCK): nenhum pagamento real é feito. O saldo só é creditado quando o fornecedor confirmar.</Alert>
          )}
          {deposit.status === "COMPLETED" && <Alert kind="success">Depósito creditado na sua carteira.</Alert>}
        </Card>
      )}
    </>
  );
}
