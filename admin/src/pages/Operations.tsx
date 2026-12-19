import { useState } from "react";
import { Admin } from "../api/admin";
import { errorText } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Alert, Badge, Card, Loading, Pager, ReasonDialog, Score, Short } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { formatDate, formatMoney } from "../utils/money";

type Dlg = { kind: "reject" | "reverse"; id: string } | null;

export function WithdrawalsPage() {
  const [status, setStatus] = useState("PENDING_REVIEW");
  const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useLoad(() => Admin.withdrawals({ status: status || undefined, page }), [status, page]);
  const [dlg, setDlg] = useState<Dlg>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  async function run(fn: () => Promise<unknown>, ok: string) {
    setErr(null); setMsg(null);
    try { await fn(); setMsg(ok); reload(); } catch (e) { setErr(errorText(e)); }
  }
  return (
    <>
      <h1>Levantamentos</h1>
      <div className="filters-row">
        <label className="field"><span>Estado</span>
          <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            {["PENDING_REVIEW", "PROCESSING", "COMPLETED", "REJECTED", "FAILED", "CANCELLED", ""].map((s) => <option key={s} value={s}>{s || "Todos"}</option>)}
          </select>
        </label>
      </div>
      {(error || err) && <Alert kind="error">{error ?? err}</Alert>}{msg && <Alert kind="success">{msg}</Alert>}
      <Card>
        {loading ? <Loading /> : data?.items.length === 0 ? <p className="muted">Sem resultados.</p> : (
          <div className="table-wrap"><table>
            <thead><tr><th>Data</th><th>Utilizador</th><th>Montante</th><th>Destino</th><th>Risco</th><th>Motivo da retenção</th><th>Estado</th><th /></tr></thead>
            <tbody>{data?.items.map((w) => (
              <tr key={w.id}>
                <td>{formatDate(w.created_at)}</td><td><Short id={w.user_id} /></td>
                <td>{formatMoney(w.amount, w.currency)}</td><td className="mono">{w.destination_masked}</td>
                <td><Score value={w.risk_score} /></td>
                <td className="wrap">{w.review_reason ?? "—"}{w.contested_at && <><br /><span className="tag">CONTESTADO</span> {w.contest_reason}</>}{w.rejection_reason && <><br /><small>Recusa: {w.rejection_reason}</small></>}</td>
                <td><Badge status={w.status} /></td>
                <td>{w.status === "PENDING_REVIEW" && (
                  <div className="row-actions">
                    <button className="small" onClick={() => { if (window.confirm(`Aprovar ${formatMoney(w.amount, w.currency)} para ${w.destination_masked}? O pedido segue para o fornecedor.`)) void run(() => Admin.approveWithdrawal(w.id), "Levantamento aprovado."); }}>Aprovar</button>
                    <button className="small danger" onClick={() => setDlg({ kind: "reject", id: w.id })}>Recusar</button>
                  </div>)}</td>
              </tr>))}</tbody>
          </table></div>
        )}
        {data && <Pager page={data.page} pages={data.pages} onPage={setPage} />}
      </Card>
      {dlg && <ReasonDialog title="Recusar levantamento" confirmText="Recusar" danger onCancel={() => setDlg(null)}
        onConfirm={async (r) => { await run(() => Admin.rejectWithdrawal(dlg.id, r), "Levantamento recusado; fundos libertados."); setDlg(null); }} />}
    </>
  );
}

export function PaymentsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "ADMIN";
  const [status, setStatus] = useState("PENDING_REVIEW");
  const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useLoad(() => Admin.payments({ status: status || undefined, page }), [status, page]);
  const [dlg, setDlg] = useState<Dlg>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  async function run(fn: () => Promise<unknown>, ok: string) {
    setErr(null); setMsg(null);
    try { await fn(); setMsg(ok); reload(); } catch (e) { setErr(errorText(e)); }
  }
  return (
    <>
      <h1>Pagamentos</h1>
      <div className="filters-row">
        <label className="field"><span>Estado</span>
          <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            {["PENDING_REVIEW", "COMPLETED", "REJECTED", "FAILED", "REVERSED", ""].map((s) => <option key={s} value={s}>{s || "Todos"}</option>)}
          </select>
        </label>
      </div>
      {(error || err) && <Alert kind="error">{error ?? err}</Alert>}{msg && <Alert kind="success">{msg}</Alert>}
      <Card>
        {loading ? <Loading /> : data?.items.length === 0 ? <p className="muted">Sem resultados.</p> : (
          <div className="table-wrap"><table>
            <thead><tr><th>Data</th><th>Referência</th><th>Pagador</th><th>Carteira destino</th><th>Montante</th><th>Risco</th><th>Notas</th><th>Estado</th><th /></tr></thead>
            <tbody>{data?.items.map((p) => (
              <tr key={p.id}>
                <td>{formatDate(p.created_at)}</td><td className="mono">{p.reference}</td><td><Short id={p.payer_user_id} /></td>
                <td><Short id={p.payee_wallet_id} /></td><td>{formatMoney(p.amount, p.currency)}</td>
                <td><Score value={p.risk_score} /></td><td className="wrap">{p.reason ?? p.description ?? "—"}</td><td><Badge status={p.status} /></td>
                <td><div className="row-actions">
                  {p.status === "PENDING_REVIEW" && <>
                    <button className="small" onClick={() => { if (window.confirm("Aprovar e executar este pagamento?")) void run(() => Admin.approvePayment(p.id), "Pagamento aprovado."); }}>Aprovar</button>
                    <button className="small danger" onClick={() => setDlg({ kind: "reject", id: p.id })}>Recusar</button></>}
                  {p.status === "COMPLETED" && isAdmin && <button className="small danger" onClick={() => setDlg({ kind: "reverse", id: p.id })}>Reverter</button>}
                </div></td>
              </tr>))}</tbody>
          </table></div>
        )}
        {data && <Pager page={data.page} pages={data.pages} onPage={setPage} />}
      </Card>
      {dlg && <ReasonDialog title={dlg.kind === "reject" ? "Recusar pagamento" : "Reverter pagamento"} confirmText={dlg.kind === "reject" ? "Recusar" : "Reverter"} danger
        onCancel={() => setDlg(null)}
        onConfirm={async (r) => { await run(() => dlg.kind === "reject" ? Admin.rejectPayment(dlg.id, r) : Admin.reversePayment(dlg.id, r), dlg.kind === "reject" ? "Pagamento recusado." : "Pagamento revertido."); setDlg(null); }} />}
    </>
  );
}
