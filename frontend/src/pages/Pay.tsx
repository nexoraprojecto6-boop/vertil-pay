import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { PaymentApi, WalletApi } from "../api/endpoints";
import type { Payment } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Alert, Card, Input, Loading, WalletSelect } from "../components/ui";
import { useAction, useLoad } from "../utils/hooks";
import { formatMoney, newIdempotencyKey, parseAmountInput } from "../utils/money";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function PayPage() {
  const { user } = useAuth();
  const wallets = useLoad(() => WalletApi.list());
  const [from, setFrom] = useState("");
  const [f, setF] = useState({ to: "", amount: "", description: "" });
  const [key, setKey] = useState(newIdempotencyKey);
  const [result, setResult] = useState<Payment | null>(null);
  const a = useAction();
  const wid = from || wallets.data?.[0]?.id || "";
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => { setF({ ...f, [k]: e.target.value }); setKey(newIdempotencyKey()); };
  const toOk = UUID_RE.test(f.to.trim());
  const amountOk = parseAmountInput(f.amount) !== null;

  async function submit(e: FormEvent) {
    e.preventDefault();
    const amount = parseAmountInput(f.amount);
    if (!amount || !toOk) return;
    const p = await a.run(() => PaymentApi.create({
      from_wallet_id: wid, to_wallet_id: f.to.trim(), amount, ...(f.description ? { description: f.description } : {}),
    }, key));
    if (p) { setResult(p); setF({ to: "", amount: "", description: "" }); setKey(newIdempotencyKey()); wallets.reload(); }
  }
  if (wallets.loading) return <Loading />;
  return (
    <>
      <h1>Pagar</h1>
      <p className="muted">Pagamentos entre carteiras VERTIL PAY na mesma moeda. Peça ao destinatário o ID da carteira (em Carteiras).</p>
      {user?.identity_status !== "VERIFIED" && <Alert kind="warn">Precisa de verificar a identidade. <Link to="/identity">Verificar</Link></Alert>}
      <Card>
        <form onSubmit={submit}>
          {a.error && <Alert kind="error">{a.error}</Alert>}
          <WalletSelect label="Pagar a partir de" wallets={wallets.data ?? []} value={wid} onChange={(v) => { setFrom(v); setKey(newIdempotencyKey()); }} />
          <Input label="ID da carteira do destinatário" value={f.to} onChange={set("to")} autoComplete="off" className="mono"
            hint={f.to && !toOk ? "ID inválido (formato UUID)." : undefined} required />
          <Input label="Montante" inputMode="decimal" value={f.amount} onChange={set("amount")} placeholder="0,00" required />
          <Input label="Descrição (opcional)" value={f.description} onChange={set("description")} maxLength={140} />
          <button disabled={a.busy || !toOk || !amountOk || user?.identity_status !== "VERIFIED"}>{a.busy ? "A enviar…" : "Pagar"}</button>
        </form>
      </Card>
      {result && (
        <Alert kind={result.status === "COMPLETED" ? "success" : "info"}>
          {result.status === "COMPLETED"
            ? `Pagamento de ${formatMoney(result.amount, result.currency)} concluído.`
            : "Pagamento em revisão manual por segurança; ainda não foi debitado."} Referência: {result.reference}
        </Alert>
      )}
    </>
  );
}
