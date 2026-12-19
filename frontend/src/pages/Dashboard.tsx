import { Link } from "react-router-dom";
import { TransactionApi, WalletApi } from "../api/endpoints";
import { useAuth } from "../auth/AuthContext";
import { Alert, Badge, Card, Loading, label } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { formatDate, formatMoney } from "../utils/money";

export function Dashboard() {
  const { user } = useAuth();
  const wallets = useLoad(() => WalletApi.list());
  const txs = useLoad(() => TransactionApi.list({ page: 1 }));
  return (
    <>
      <h1>Olá, {user?.full_name.split(" ")[0]}</h1>
      {user && user.identity_status !== "VERIFIED" && (
        <Alert kind="warn">
          A sua identidade ainda não está verificada ({label(user.identity_status)}). Levantamentos e pagamentos exigem
          verificação. <Link to="/identity">Verificar agora</Link>
        </Alert>
      )}
      {wallets.error && <Alert kind="error">{wallets.error}</Alert>}
      <div className="grid">
        {wallets.loading && <Loading />}
        {wallets.data?.map((w) => (
          <Card key={w.id} title={`Carteira ${w.currency}`}>
            <div className="balance">{formatMoney(w.available_balance, w.currency)}</div>
            <p className="muted">Reservado: {formatMoney(w.reserved_balance, w.currency)}</p>
            <Badge status={w.status} />
          </Card>
        ))}
      </div>
      <div className="actions">
        <Link className="btn" to="/deposit">Depositar</Link>
        <Link className="btn secondary" to="/withdrawals">Levantar</Link>
        <Link className="btn secondary" to="/pay">Pagar</Link>
      </div>
      <Card title="Últimos movimentos" actions={<Link to="/transactions">Ver todos</Link>}>
        {txs.error && <Alert kind="error">{txs.error}</Alert>}
        {txs.loading ? <Loading /> : txs.data && txs.data.items.length === 0 ? <p className="muted">Ainda sem movimentos.</p> : (
          <ul className="list">
            {txs.data?.items.slice(0, 5).map((t) => (
              <li key={t.id}>
                <span>{label(t.type)}<small>{formatDate(t.created_at)}</small></span>
                <span>{formatMoney(t.amount, t.currency)} <Badge status={t.status} /></span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
