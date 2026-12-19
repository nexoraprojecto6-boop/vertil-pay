import { Link } from "react-router-dom";
import { Admin } from "../api/admin";
import { useAuth } from "../auth/AuthContext";
import { Alert, Card, Loading } from "../components/ui";
import { useLoad } from "../utils/hooks";

export function Overview() {
  const { user } = useAuth();
  const { data, error, loading, reload } = useLoad(async () => {
    const [identity, withdrawals, payments, alerts] = await Promise.all([
      Admin.identityPending(),
      Admin.withdrawals({ status: "PENDING_REVIEW", page_size: 1 }),
      Admin.payments({ status: "PENDING_REVIEW", page_size: 1 }),
      Admin.alerts({ status: "OPEN", page_size: 1 }),
    ]);
    return { identity: identity.length, withdrawals: withdrawals.total, payments: payments.total, alerts: alerts.total };
  });
  const tiles: [string, string, number | undefined][] = [
    ["/identity", "Verificações por rever", data?.identity], ["/withdrawals", "Levantamentos por rever", data?.withdrawals],
    ["/payments", "Pagamentos por rever", data?.payments], ["/alerts", "Alertas de fraude abertos", data?.alerts],
  ];
  return (
    <>
      <h1>Resumo</h1>
      <p className="muted">Sessão de {user?.full_name} ({user?.role}). Fila de trabalho atual:</p>
      {error && <Alert kind="error">{error}</Alert>}
      {loading ? <Loading /> : (
        <div className="stats">
          {tiles.map(([to, text, n]) => (
            <Link key={to} to={to} className={`stat ${n ? "hot" : ""}`}><b>{n ?? "—"}</b>{text}</Link>
          ))}
        </div>
      )}
      <Card><button className="ghost" onClick={reload}>Atualizar</button></Card>
    </>
  );
}
