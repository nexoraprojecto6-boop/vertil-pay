import { useState, type FormEvent } from "react";
import { WalletApi, WithdrawalApi } from "../api/endpoints";
import type { Withdrawal } from "../api/types";
import { Alert, Badge, Card, Input, Loading, Pager, WalletSelect } from "../components/ui";
import { useAuth } from "../auth/AuthContext";
import { useAction, useLoad } from "../utils/hooks";
import { formatDate, formatMoney, newIdempotencyKey, parseAmountInput } from "../utils/money";
import { Link } from "react-router-dom";

export function WithdrawalsPage() {
  const { user } = useAuth();
  const wallets = useLoad(() => WalletApi.list());
  const [page, setPage] = useState(1);
  const list = useLoad(() => WithdrawalApi.list(page), [page]);
  const [walletId, setWalletId] = useState("");
  const [f, setF] = useState({ amount: "", iban: "", holder: "" });
  const [key, setKey] = useState(newIdempotencyKey);
  const [result, setResult] = useState<Withdrawal | null>(null);
  const a = useAction();
  const row = useAction();
  const wid = walletId || wallets.data?.[0]?.id || "";
  const verified = user?.identity_status === "VERIFIED";
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => { setF({ ...f, [k]: e.target.value }); setKey(newIdempotencyKey()); };
  const amountOk = parseAmountInput(f.amount) !== null;

  async function submit(e: FormEvent) {
    e.preventDefault();
    const amount = parseAmountInput(f.amount);
    if (!amount) return;
    const w = await a.run(() => WithdrawalApi.create({ wallet_id: wid, amount, iban: f.iban, holder_name: f.holder }, key));
    if (w) { setResult(w); setF({ amount: "", iban: "", holder: "" }); setKey(newIdempotencyKey()); list.reload(); wallets.reload(); }
  }
  async function cancel(id: string) {
    if (!window.confirm("Cancelar este levantamento? Os fundos reservados serão libertados.")) return;
    if (await row.run(() => WithdrawalApi.cancel(id))) { list.reload(); wallets.reload(); }
  }
  async function contest(id: string) {
    const reason = window.prompt("Explique porque contesta a recusa (mín. 3 caracteres):");
    if (reason && reason.trim().length >= 3 && await row.run(() => WithdrawalApi.contest(id, reason.trim()), "Contestação enviada para revisão.")) list.reload();
  }

  if (wallets.loading) return <Loading />;
  return (
    <>
      <h1>Levantamentos</h1>
      {!verified && <Alert kind="warn">Precisa de verificar a identidade antes de levantar. <Link to="/identity">Verificar</Link></Alert>}
      <Card title="Novo levantamento">
        <form onSubmit={submit}>
          {a.error && <Alert kind="error">{a.error}</Alert>}
          <WalletSelect wallets={wallets.data ?? []} value={wid} onChange={(v) => { setWalletId(v); setKey(newIdempotencyKey()); }} />
          <Input label="Montante" inputMode="decimal" value={f.amount} onChange={set("amount")} placeholder="0,00"
            hint={f.amount && !amountOk ? "Valor inválido." : undefined} required />
          <Input label="IBAN de destino" value={f.iban} onChange={set("iban")} autoComplete="off" required minLength={15} maxLength={42} />
          <Input label="Titular da conta" value={f.holder} onChange={set("holder")} autoComplete="off" required minLength={2} />
          <button disabled={a.busy || !verified || !amountOk}>{a.busy ? "A enviar…" : "Pedir levantamento"}</button>
        </form>
        {result && (
          <Alert kind={result.status === "PENDING_REVIEW" ? "info" : "success"}>
            {result.status === "PENDING_REVIEW"
              ? "Pedido recebido e em revisão manual por segurança. Os fundos ficam reservados até à decisão."
              : "Pedido enviado para processamento."} Referência: {result.reference}
          </Alert>
        )}
      </Card>
      <Card title="Histórico">
        {row.error && <Alert kind="error">{row.error}</Alert>}
        {row.done && <Alert kind="success">{row.done}</Alert>}
        {list.error && <Alert kind="error">{list.error}</Alert>}
        {list.loading ? <Loading /> : list.data?.items.length === 0 ? <p className="muted">Sem levantamentos.</p> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Data</th><th>Destino</th><th>Montante</th><th>Estado</th><th /></tr></thead>
              <tbody>
                {list.data?.items.map((w) => (
                  <tr key={w.id}>
                    <td>{formatDate(w.created_at)}</td>
                    <td className="mono">{w.destination_masked}</td>
                    <td>{formatMoney(w.amount, w.currency)}</td>
                    <td><Badge status={w.status} />{w.rejection_reason && <small> {w.rejection_reason}</small>}</td>
                    <td>
                      {w.status === "PENDING_REVIEW" && <button className="ghost" onClick={() => void cancel(w.id)}>Cancelar</button>}
                      {w.status === "REJECTED" && !w.contested_at && <button className="ghost" onClick={() => void contest(w.id)}>Contestar</button>}
                      {w.contested_at && <small>Contestado</small>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {list.data && <Pager page={list.data.page} pages={list.data.pages} onPage={setPage} />}
      </Card>
    </>
  );
}
