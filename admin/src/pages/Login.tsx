import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { ApiError, errorText } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/ui";

export function LoginPage() {
  const { user, login, notice } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mfa, setMfa] = useState("");
  const [needMfa, setNeedMfa] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/" replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      await login(email, password, mfa || undefined);
      nav((loc.state as { from?: string } | null)?.from ?? "/", { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.code === "MFA_REQUIRED") setNeedMfa(true);
      else if (err instanceof Error && err.message === "NOT_STAFF") setError("Esta conta não tem acesso à administração.");
      else setError(errorText(err));
    } finally { setPassword(""); setBusy(false); }
  }
  return (
    <main className="center">
      <form className="auth-box" onSubmit={submit}>
        <div className="brand big">VERTIL <b>PAY</b></div>
        <h1>Administração</h1>
        {notice && <Alert kind="info">{notice}</Alert>}
        {error && <Alert kind="error">{error}</Alert>}
        {needMfa && <Alert kind="info">Introduza o código MFA.</Alert>}
        <label className="field"><span>Email</span><input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        <label className="field"><span>Palavra-passe</span><input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
        {needMfa && <label className="field"><span>Código MFA</span><input inputMode="numeric" pattern="[0-9]{6}" maxLength={6} value={mfa} onChange={(e) => setMfa(e.target.value)} required /></label>}
        <button disabled={busy}>{busy ? "A entrar…" : "Entrar"}</button>
      </form>
    </main>
  );
}
