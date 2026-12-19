import { useState, type FormEvent } from "react";
import { AuthApi, UserApi } from "../api/endpoints";
import type { MfaSetup } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Alert, Card, Input, Loading } from "../components/ui";
import { useAction, useLoad } from "../utils/hooks";
import { formatDate } from "../utils/money";

export function SecurityPage() {
  const { user, reloadUser } = useAuth();
  const [name, setName] = useState(user?.full_name ?? "");
  const [phone, setPhone] = useState(user?.phone ?? "");
  const [pw, setPw] = useState({ current: "", next: "" });
  const [mfa, setMfa] = useState<MfaSetup | null>(null);
  const [code, setCode] = useState("");
  const profile = useAction();
  const pass = useAction();
  const mfaA = useAction();
  const sess = useLoad(() => UserApi.sessions());
  const sessA = useAction();

  async function saveProfile(e: FormEvent) {
    e.preventDefault();
    if (await profile.run(() => UserApi.update({ full_name: name, ...(phone ? { phone } : {}) }), "Perfil atualizado.")) await reloadUser();
  }
  async function changePw(e: FormEvent) {
    e.preventDefault();
    await pass.run(() => AuthApi.changePassword(pw.current, pw.next), "Palavra-passe alterada. As outras sessões foram terminadas.");
    setPw({ current: "", next: "" });
    sess.reload();
  }
  return (
    <>
      <h1>Conta e segurança</h1>
      <Card title="Perfil">
        <form onSubmit={saveProfile}>
          {profile.error && <Alert kind="error">{profile.error}</Alert>}
          {profile.done && <Alert kind="success">{profile.done}</Alert>}
          <p className="muted">Email: {user?.email}</p>
          <Input label="Nome completo" value={name} onChange={(e) => setName(e.target.value)} minLength={2} required />
          <Input label="Telefone" type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
          <button disabled={profile.busy}>Guardar</button>
        </form>
      </Card>
      <Card title="Alterar palavra-passe">
        <form onSubmit={changePw}>
          {pass.error && <Alert kind="error">{pass.error}</Alert>}
          {pass.done && <Alert kind="success">{pass.done}</Alert>}
          <Input label="Palavra-passe atual" type="password" autoComplete="current-password" value={pw.current}
            onChange={(e) => setPw({ ...pw, current: e.target.value })} required />
          <Input label="Nova palavra-passe" type="password" autoComplete="new-password" value={pw.next}
            onChange={(e) => setPw({ ...pw, next: e.target.value })} minLength={10} required
            hint="Mínimo 10 caracteres, com maiúscula, minúscula e dígito." />
          <button disabled={pass.busy}>Alterar</button>
        </form>
      </Card>
      <Card title="Autenticação em dois passos (MFA)">
        {user?.mfa_enabled ? <Alert kind="success">MFA ativo.</Alert> : (
          <>
            {mfaA.error && <Alert kind="error">{mfaA.error}</Alert>}
            {mfaA.done && <Alert kind="success">{mfaA.done}</Alert>}
            {!mfa ? (
              <button disabled={mfaA.busy} onClick={async () => setMfa((await mfaA.run(() => AuthApi.mfaSetup())) ?? null)}>Configurar MFA</button>
            ) : (
              <form onSubmit={async (e) => { e.preventDefault(); if (await mfaA.run(() => AuthApi.mfaEnable(code), "MFA ativado.")) { setMfa(null); await reloadUser(); } }}>
                <p>Adicione esta chave à sua aplicação de autenticação (Google Authenticator, Authy…) e introduza o código gerado.</p>
                <p className="mono secret">{mfa.secret}</p>
                <p className="muted">Guarde-a num local seguro; não será mostrada novamente.</p>
                <Input label="Código de 6 dígitos" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} value={code}
                  onChange={(e) => setCode(e.target.value)} required />
                <button disabled={mfaA.busy}>Ativar</button>
              </form>
            )}
          </>
        )}
      </Card>
      <Card title="Sessões ativas">
        {sessA.error && <Alert kind="error">{sessA.error}</Alert>}
        {sess.loading ? <Loading /> : (
          <ul className="list">
            {sess.data?.map((s) => (
              <li key={s.id}>
                <span>{s.current ? "Esta sessão" : (s.user_agent ?? "Dispositivo desconhecido").slice(0, 60)}
                  <small>IP {s.ip_address ?? "—"} · última atividade {formatDate(s.last_seen_at)}</small></span>
                {!s.current && <button className="ghost" onClick={async () => { if (await sessA.run(() => UserApi.revokeSession(s.id))) sess.reload(); }}>Terminar</button>}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
