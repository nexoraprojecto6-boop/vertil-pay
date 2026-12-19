import { useState } from "react";
import { Admin } from "../api/admin";
import { errorText } from "../api/client";
import type { Role, User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Alert, Badge, Card, Loading, Pager, ReasonDialog, Short } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { formatDate } from "../utils/money";

export function UsersPage() {
  const { user: me } = useAuth();
  const isAdmin = me?.role === "ADMIN";
  const [page, setPage] = useState(1);
  const [f, setF] = useState({ email: "", status: "", identity_status: "" });
  const [applied, setApplied] = useState(f);
  const { data, error, loading, reload } = useLoad(() => Admin.users({ page, email: applied.email || undefined,
    status: applied.status || undefined, identity_status: applied.identity_status || undefined }), [page, applied]);
  const [dlg, setDlg] = useState<{ u: User; to: string } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function changeRole(u: User, role: Role) {
    if (role === u.role || !window.confirm(`Alterar a função de ${u.email} para ${role}?`)) return;
    setErr(null); setMsg(null);
    try { await Admin.setRole(u.id, role); setMsg("Função alterada."); reload(); } catch (e) { setErr(errorText(e)); }
  }
  return (
    <>
      <h1>Utilizadores</h1>
      <form className="filters-row" onSubmit={(e) => { e.preventDefault(); setPage(1); setApplied(f); }}>
        <label className="field"><span>Email contém</span><input value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} maxLength={100} /></label>
        <label className="field"><span>Conta</span>
          <select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
            {["", "ACTIVE", "PENDING_VERIFICATION", "SUSPENDED", "CLOSED"].map((s) => <option key={s} value={s}>{s || "Todas"}</option>)}
          </select></label>
        <label className="field"><span>Identidade</span>
          <select value={f.identity_status} onChange={(e) => setF({ ...f, identity_status: e.target.value })}>
            {["", "NOT_STARTED", "PENDING", "PROCESSING", "VERIFIED", "REJECTED", "NEEDS_REVIEW", "EXPIRED"].map((s) => <option key={s} value={s}>{s || "Todas"}</option>)}
          </select></label>
        <button>Filtrar</button>
      </form>
      {(error || err) && <Alert kind="error">{error ?? err}</Alert>}{msg && <Alert kind="success">{msg}</Alert>}
      <Card>
        {loading ? <Loading /> : data?.items.length === 0 ? <p className="muted">Sem resultados.</p> : (
          <div className="table-wrap"><table>
            <thead><tr><th>ID</th><th>Nome / email</th><th>Criada</th><th>Conta</th><th>Identidade</th><th>MFA</th><th>Função</th>{isAdmin && <th />}</tr></thead>
            <tbody>{data?.items.map((u) => (
              <tr key={u.id}>
                <td><Short id={u.id} /></td><td>{u.full_name}<small>{u.email}</small></td><td>{formatDate(u.created_at)}</td>
                <td><Badge status={u.status} /></td><td><Badge status={u.identity_status} /></td><td>{u.mfa_enabled ? "Sim" : "Não"}</td>
                <td>{isAdmin && u.id !== me?.id ? (
                  <select value={u.role} onChange={(e) => void changeRole(u, e.target.value as Role)}>
                    {["USER", "OPERATOR", "ADMIN"].map((r) => <option key={r}>{r}</option>)}
                  </select>) : u.role}</td>
                {isAdmin && <td>{u.id !== me?.id && (u.status === "ACTIVE"
                  ? <button className="small danger" onClick={() => setDlg({ u, to: "SUSPENDED" })}>Suspender</button>
                  : u.status === "SUSPENDED" ? <button className="small" onClick={() => setDlg({ u, to: "ACTIVE" })}>Reativar</button> : null)}</td>}
              </tr>))}</tbody>
          </table></div>
        )}
        {data && <Pager page={data.page} pages={data.pages} onPage={setPage} />}
        {data && <p className="muted">{data.total} utilizador(es)</p>}
      </Card>
      {dlg && <ReasonDialog title={`${dlg.to === "SUSPENDED" ? "Suspender" : "Reativar"} ${dlg.u.email}`} confirmText={dlg.to === "SUSPENDED" ? "Suspender" : "Reativar"} danger={dlg.to === "SUSPENDED"}
        onCancel={() => setDlg(null)}
        onConfirm={async (reason) => { try { await Admin.setStatus(dlg.u.id, dlg.to, reason); setMsg("Estado atualizado (sessões revogadas se suspensa)."); reload(); } catch (e) { setErr(errorText(e)); } setDlg(null); }} />}
    </>
  );
}
