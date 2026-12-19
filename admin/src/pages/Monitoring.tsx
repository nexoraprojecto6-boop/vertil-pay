import { useState } from "react";
import { Link } from "react-router-dom";
import { Admin } from "../api/admin";
import { errorText } from "../api/client";
import type { Reconciliation } from "../api/types";
import { Alert, Badge, Card, Loading, Pager, ReasonDialog, Score, Short } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { formatDate } from "../utils/money";

const ENTITY_ROUTE: Record<string, string> = { withdrawal: "/withdrawals", payment: "/payments" };

export function AlertsPage() {
  const [status, setStatus] = useState("OPEN");
  const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useLoad(() => Admin.alerts({ status: status || undefined, page }), [status, page]);
  const [resolving, setResolving] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  return (
    <>
      <h1>Alertas de fraude</h1>
      <p className="muted">Retenções são sempre temporárias: decida na página da operação (aprovar/recusar) e depois marque o alerta como resolvido. Alertas “Contestado” vêm de utilizadores que contestaram uma recusa.</p>
      <div className="filters-row">
        <label className="field"><span>Estado</span>
          <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            {["OPEN", "CONTESTED", "RESOLVED", ""].map((s) => <option key={s} value={s}>{s || "Todos"}</option>)}
          </select>
        </label>
      </div>
      {(error || err) && <Alert kind="error">{error ?? err}</Alert>}
      <Card>
        {loading ? <Loading /> : data?.items.length === 0 ? <p className="muted">Sem alertas.</p> : (
          <div className="table-wrap"><table>
            <thead><tr><th>Data</th><th>Utilizador</th><th>Operação</th><th>Pontuação</th><th>Decisão</th><th>Motivos</th><th>Estado</th><th /></tr></thead>
            <tbody>{data?.items.map((a) => (
              <tr key={a.id}>
                <td>{formatDate(a.created_at)}</td><td><Short id={a.user_id} /></td>
                <td>{ENTITY_ROUTE[a.entity_type] ? <Link to={ENTITY_ROUTE[a.entity_type]}>{a.entity_type}</Link> : a.entity_type} <Short id={a.entity_id} /></td>
                <td><Score value={a.score} /></td><td><Badge status={a.decision} /></td>
                <td className="wrap">{a.reasons.map((r) => <div key={r.code}><span className="tag">{r.code}</span>{r.reason}</div>)}{a.resolution_note && <small>Nota: {a.resolution_note}</small>}</td>
                <td><Badge status={a.status} /></td>
                <td>{a.status !== "RESOLVED" && <button className="small" onClick={() => setResolving(a.id)}>Resolver</button>}</td>
              </tr>))}</tbody>
          </table></div>
        )}
        {data && <Pager page={data.page} pages={data.pages} onPage={setPage} />}
      </Card>
      {resolving && <ReasonDialog title="Resolver alerta" confirmText="Marcar resolvido" onCancel={() => setResolving(null)}
        onConfirm={async (note) => { try { await Admin.resolveAlert(resolving, note); reload(); } catch (e) { setErr(errorText(e)); } setResolving(null); }} />}
    </>
  );
}

export function AuditPage() {
  const [page, setPage] = useState(1);
  const [action, setAction] = useState("");
  const [actor, setActor] = useState("");
  const [applied, setApplied] = useState({ action: "", actor: "" });
  const { data, error, loading } = useLoad(() => Admin.audit({ page, action: applied.action || undefined, actor_user_id: applied.actor || undefined }), [page, applied]);
  return (
    <>
      <h1>Auditoria</h1>
      <form className="filters-row" onSubmit={(e) => { e.preventDefault(); setPage(1); setApplied({ action: action.trim(), actor: actor.trim() }); }}>
        <label className="field"><span>Ação (ex.: withdrawal.approved)</span><input value={action} onChange={(e) => setAction(e.target.value)} maxLength={64} /></label>
        <label className="field"><span>ID do autor (UUID)</span><input value={actor} onChange={(e) => setActor(e.target.value)} className="mono" /></label>
        <button>Filtrar</button>
      </form>
      {error && <Alert kind="error">{error}</Alert>}
      <Card>
        {loading ? <Loading /> : data?.items.length === 0 ? <p className="muted">Sem registos.</p> : (
          <div className="table-wrap"><table>
            <thead><tr><th>Data</th><th>Ação</th><th>Autor</th><th>Entidade</th><th>IP</th><th>Pedido</th><th>Detalhes</th></tr></thead>
            <tbody>{data?.items.map((l) => (
              <tr key={l.id}>
                <td>{formatDate(l.created_at)}</td><td className="mono">{l.action}</td><td><Short id={l.actor_user_id} /></td>
                <td>{l.entity_type} <Short id={l.entity_id} /></td><td>{l.ip_address ?? "—"}</td><td><Short id={l.request_id} /></td>
                <td><pre className="json">{Object.keys(l.details).length ? JSON.stringify(l.details, null, 1) : ""}</pre></td>
              </tr>))}</tbody>
          </table></div>
        )}
        {data && <Pager page={data.page} pages={data.pages} onPage={setPage} />}
      </Card>
    </>
  );
}

export function ReconciliationPage() {
  const [run, setRun] = useState<Reconciliation | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  return (
    <>
      <h1>Reconciliação interna</h1>
      <p className="muted">Verifica o ledger (lançamentos equilibrados, ativos = passivos, sem saldos negativos, reservas = levantamentos em curso). A reconciliação com extratos do fornecedor ainda não existe.</p>
      {err && <Alert kind="error">{err}</Alert>}
      <Card>
        <button disabled={busy} onClick={async () => { setBusy(true); setErr(null); try { setRun(await Admin.reconcile()); } catch (e) { setErr(errorText(e)); } finally { setBusy(false); } }}>
          {busy ? "A executar…" : "Executar agora"}
        </button>
      </Card>
      {run && (
        <Card title={`Resultado — ${formatDate(run.created_at)}`}>
          <Alert kind={run.ok ? "success" : "error"}>{run.ok ? "Sem discrepâncias." : `${run.discrepancies.length} discrepância(s) encontrada(s). Investigue antes de qualquer ajuste manual.`}</Alert>
          <p className="muted">Verificados: {Object.entries(run.checked).map(([k, v]) => `${k}: ${v}`).join(" · ")}</p>
          {run.discrepancies.length > 0 && <pre className="json">{JSON.stringify(run.discrepancies, null, 2)}</pre>}
        </Card>
      )}
    </>
  );
}
