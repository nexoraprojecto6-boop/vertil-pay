import { useState, type FormEvent } from "react";
import { WalletApi } from "../api/endpoints";
import { Alert, Badge, Card, Loading, Select } from "../components/ui";
import { useAction, useLoad } from "../utils/hooks";
import { formatMoney } from "../utils/money";

const CURRENCIES = ["AOA", "USD"];  // espelha SUPPORTED_CURRENCIES do backend

export function WalletsPage() {
  const { data, error, loading, reload } = useLoad(() => WalletApi.list());
  const [currency, setCurrency] = useState("USD");
  const a = useAction();
  const free = CURRENCIES.filter((c) => !data?.some((w) => w.currency === c));

  async function create(e: FormEvent) {
    e.preventDefault();
    if (await a.run(() => WalletApi.create(currency), "Carteira criada.")) reload();
  }
  return (
    <>
      <h1>Carteiras</h1>
      {error && <Alert kind="error">{error}</Alert>}
      {loading ? <Loading /> : (
        <div className="grid">
          {data?.map((w) => (
            <Card key={w.id} title={w.currency}>
              <div className="balance">{formatMoney(w.available_balance, w.currency)}</div>
              <p className="muted">Reservado: {formatMoney(w.reserved_balance, w.currency)}</p>
              <p className="mono" title="Use este ID para receber pagamentos">ID: {w.id}</p>
              <Badge status={w.status} />
            </Card>
          ))}
        </div>
      )}
      {free.length > 0 && (
        <Card title="Abrir nova carteira">
          <form onSubmit={create} className="inline">
            {a.error && <Alert kind="error">{a.error}</Alert>}
            {a.done && <Alert kind="success">{a.done}</Alert>}
            <Select label="Moeda" value={currency} onChange={(e) => setCurrency(e.target.value)}>
              {free.map((c) => <option key={c}>{c}</option>)}
            </Select>
            <button disabled={a.busy}>Criar carteira</button>
          </form>
        </Card>
      )}
    </>
  );
}
