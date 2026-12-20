import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { errorText } from "../api/client";
import { UserApi } from "../api/endpoints";
import { P2pApi } from "../api/p2p";
import { useAuth } from "../auth/AuthContext";
import { Alert, Badge, Card, Select, label } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { getDisplayCurrency, setDisplayCurrency } from "../utils/usdc";

export function ProfilePage() {
  const { user } = useAuth();
  const rates = useLoad(() => P2pApi.rates());
  const [display, setDisplay] = useState(getDisplayCurrency());
  const [name, setName] = useState(user?.full_name ?? "");
  const [phone, setPhone] = useState(user?.phone ?? "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  if (!user) return null;

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null); setOk(false);
    try { await UserApi.update({ full_name: name, phone: phone || undefined }); setOk(true); } catch (ex) { setErr(errorText(ex)); } finally { setBusy(false); }
  }
  return (
    <>
      <h1>Perfil</h1>
      <div className="p2p-grid">
        <Card title="Dados pessoais">
          <form onSubmit={save}>
            {err && <Alert kind="error">{err}</Alert>}
            {ok && <Alert kind="success">Dados atualizados. Atualize a página para ver o novo nome.</Alert>}
            <div className="p2p-field"><label htmlFor="pf-name">Nome completo</label>
              <input id="pf-name" value={name} onChange={(e) => setName(e.target.value)} required /></div>
            <div className="p2p-field"><label htmlFor="pf-phone">Telefone</label>
              <input id="pf-phone" value={phone} onChange={(e) => setPhone(e.target.value)} /></div>
            <ul className="p2p-kv">
              <li><span>Email</span><span>{user.email}</span></li>
              <li><span>País</span><span>{user.country}</span></li>
            </ul>
            <button disabled={busy}>Guardar</button>
          </form>
        </Card>
        <Card title="Preferências">
          <Select label="Mostrar o saldo também em" value={display} onChange={(e) => { setDisplay(e.target.value); setDisplayCurrency(e.target.value); }}>
            <option value="">Só USDC</option>
            {rates.data?.rates.map((r) => <option key={r.currency} value={r.currency}>{r.currency}</option>)}
          </Select>
          <p className="muted">A conversão usa o câmbio fixo da app e serve só para visualização.</p>
        </Card>
        <Card title="Verificação e segurança">
          <p>Identidade: <Badge status={user.identity_status} /> {label(user.identity_status)}</p>
          <p>Autenticação em dois passos: {user.mfa_enabled ? "ativa" : "desligada"}</p>
          <div className="p2p-actions">
            <Link className="btn secondary" to="/identity">Identidade</Link>
            <Link className="btn secondary" to="/security">Conta e segurança</Link>
          </div>
        </Card>
        <Card title="Parceiro P2P">
          <p className="muted">Entregue USDC e receba comissões em cada operação.</p>
          <Link className="btn secondary" to="/partner">Abrir painel do parceiro</Link>
        </Card>
      </div>
    </>
  );
}
