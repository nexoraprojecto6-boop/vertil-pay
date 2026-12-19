import { useState } from "react";
import { TransactionApi, WalletApi } from "../api/endpoints";
import { Alert, Badge, Card, Input, Loading, Pager, Select, label } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { formatDate, formatMoney } from "../utils/money";

const TYPES = ["DEPOSIT", "WITHDRAWAL", "PAYMENT_SENT", "PAYMENT_RECEIVED"];

export function TransactionsPage() {
  const wallets = useLoad(() => WalletApi.list());
  const [page, setPage] = useState(1);
  const [flt, setFlt] = useState({ wallet_id: "", type: "", status: "", date_from: "", date_to: "" });
  const q = useLoad(() => TransactionApi.list({
    page, wallet_id: flt.wallet_id || undefined, type: flt.type || undefined, status: flt.status || undefined,
    date_from: flt.date_from ? new Date(flt.date_from).toISOString() : undefined,
    date_to: flt.date_to ? new Date(`${flt.date_to}T23:59:59`).toISOString() : undefined,
  }), [page, flt]);
  const set = (k: keyof typeof flt) => (e: { target: { value: string } }) => { setPage(1); setFlt({ ...flt, [k]: e.target.value }); };
  return (
    <>
      <h1>Movimentos</h1>
      <Card>
        <div className="filters">
          <Select label="Carteira" value={flt.wallet_id} onChange={set("wallet_id")}>
            <option value="">Todas</option>
            {wallets.data?.map((w) => <option key={w.id} value={w.id}>{w.currency}</option>)}
          </Select>
          <Select label="Tipo" value={flt.type} onChange={set("type")}>
            <option value="">Todos</option>
            {TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
          </Select>
          <Select label="Estado" value={flt.status} onChange={set("status")}>
            <option value="">Todos</option>
            {["PENDING", "PENDING_REVIEW", "PROCESSING", "COMPLETED", "FAILED", "REJECTED", "CANCELLED", "REVERSED"].map((s) => <option key={s} value={s}>{label(s)}</option>)}
          </Select>
          <Input label="De" type="date" value={flt.date_from} onChange={set("date_from")} />
          <Input label="Até" type="date" value={flt.date_to} onChange={set("date_to")} />
        </div>
      </Card>
      {q.error && <Alert kind="error">{q.error}</Alert>}
      <Card>
        {q.loading ? <Loading /> : q.data?.items.length === 0 ? <p className="muted">Sem resultados.</p> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Data</th><th>Tipo</th><th>Referência</th><th>Montante</th><th>Estado</th></tr></thead>
              <tbody>
                {q.data?.items.map((t) => (
                  <tr key={t.id}>
                    <td>{formatDate(t.created_at)}</td>
                    <td>{label(t.type)}{t.description && <small> {t.description}</small>}</td>
                    <td className="mono">{t.reference}</td>
                    <td>{formatMoney(t.amount, t.currency)}</td>
                    <td><Badge status={t.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {q.data && <Pager page={q.data.page} pages={q.data.pages} onPage={setPage} />}
        {q.data && <p className="muted">{q.data.total} movimento(s)</p>}
      </Card>
    </>
  );
}
