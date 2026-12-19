import { useEffect, useState } from "react";
import { Admin } from "../api/admin";
import type { AdminIdentity } from "../api/types";
import { errorText } from "../api/client";
import { Alert, Card, Loading, ReasonDialog, Short } from "../components/ui";
import { useLoad } from "../utils/hooks";
import { formatDate } from "../utils/money";

const KIND: Record<string, string> = { DOCUMENT_FRONT: "Documento (frente)", DOCUMENT_BACK: "Documento (verso)", SELFIE: "Selfie", LIVENESS: "Liveness" };

/** Imagens biométricas: carregadas só a pedido (cada acesso fica na auditoria) e libertadas ao sair. */
function Images({ v }: { v: AdminIdentity }) {
  const [urls, setUrls] = useState<{ kind: string; url: string }[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => () => urls.forEach((u) => URL.revokeObjectURL(u.url)), [urls]);
  async function load() {
    setBusy(true); setErr(null);
    try {
      const out = [];
      for (const a of v.artifacts) out.push({ kind: a.kind, url: URL.createObjectURL(await Admin.artifact(v.id, a.id)) });
      setUrls(out);
    } catch (e) { setErr(errorText(e)); } finally { setBusy(false); }
  }
  return (
    <div>
      {err && <Alert kind="error">{err}</Alert>}
      {urls.length === 0 ? (
        <button className="ghost" disabled={busy} onClick={() => void load()}>{busy ? "A carregar…" : "Ver imagens (acesso auditado)"}</button>
      ) : (
        <div className="imgs">{urls.map((u) => <figure key={u.kind}><img src={u.url} alt={KIND[u.kind] ?? u.kind} /><figcaption>{KIND[u.kind] ?? u.kind}</figcaption></figure>)}</div>
      )}
    </div>
  );
}

export function IdentityPage() {
  const { data, error, loading, reload } = useLoad(() => Admin.identityPending());
  const [dlg, setDlg] = useState<{ v: AdminIdentity; decision: "APPROVED" | "REJECTED" } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  return (
    <>
      <h1>Verificações de identidade</h1>
      <p className="muted">Aprove apenas após comparar o rosto da selfie com a fotografia do documento e confirmar que o nome coincide. Não pode rever a sua própria verificação.</p>
      {error && <Alert kind="error">{error}</Alert>}{err && <Alert kind="error">{err}</Alert>}{msg && <Alert kind="success">{msg}</Alert>}
      {loading ? <Loading /> : data?.length === 0 ? <Card><p className="muted">Sem verificações pendentes.</p></Card> : data?.map((v) => (
        <Card key={v.id} title={`Utilizador ${v.user_id.slice(0, 8)}`}>
          <p>Submetida: {formatDate(v.submitted_at)} · <Short id={v.id} /></p>
          <p>{v.risk_flags.map((f) => <span key={f} className="tag">{f}</span>)}{v.risk_flags.length === 0 && <span className="muted">Sem alertas automáticos</span>}</p>
          {v.reason && <p className="muted">{v.reason}</p>}
          <Images v={v} />
          <div className="row-actions">
            <button onClick={() => setDlg({ v, decision: "APPROVED" })}>Aprovar</button>
            <button className="danger" onClick={() => setDlg({ v, decision: "REJECTED" })}>Rejeitar</button>
          </div>
        </Card>
      ))}
      {dlg && (
        <ReasonDialog title={dlg.decision === "APPROVED" ? "Aprovar verificação" : "Rejeitar verificação"}
          confirmText={dlg.decision === "APPROVED" ? "Aprovar" : "Rejeitar"} danger={dlg.decision === "REJECTED"}
          onCancel={() => setDlg(null)}
          onConfirm={async (reason) => {
            try { await Admin.reviewIdentity(dlg.v.id, dlg.decision, reason); setMsg("Decisão registada."); setErr(null); reload(); }
            catch (e) { setErr(errorText(e)); }
            setDlg(null);
          }} />
      )}
    </>
  );
}
