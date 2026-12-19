import { useState } from "react";
import { IdentityApi } from "../api/endpoints";
import { useAuth } from "../auth/AuthContext";
import { Alert, Badge, Card, Field, Loading, Select, label } from "../components/ui";
import { useAction, useLoad } from "../utils/hooks";
import { formatDate } from "../utils/money";

const MAX_BYTES = 5 * 1024 * 1024;
const KINDS: [string, string, boolean][] = [
  ["DOCUMENT_FRONT", "Documento — frente", true], ["DOCUMENT_BACK", "Documento — verso", false],
  ["SELFIE", "Selfie (rosto bem iluminado)", true],
];

export function IdentityPage() {
  const { reloadUser } = useAuth();
  const st = useLoad(() => IdentityApi.status());
  const [accepted, setAccepted] = useState(false);
  const [docType, setDocType] = useState("ANGOLA_BI");
  const [fileErr, setFileErr] = useState<string | null>(null);
  const a = useAction();
  const v = st.data;
  const open = v && ["NOT_STARTED", "PENDING"].includes(v.status);
  const final = v && !["NOT_STARTED", "PENDING"].includes(v.status);

  const refresh = async () => { st.reload(); await reloadUser(); };

  async function onFile(kind: string, file: File | undefined) {
    if (!file) return;
    if (!["image/jpeg", "image/png"].includes(file.type)) return setFileErr("Apenas imagens JPEG ou PNG.");
    if (file.size > MAX_BYTES) return setFileErr("Ficheiro acima de 5 MB.");
    setFileErr(null);
    if (await a.run(() => IdentityApi.upload(kind, file, docType), "Ficheiro enviado.")) st.reload();
  }

  return (
    <>
      <h1>Verificação de identidade</h1>
      {st.error && <Alert kind="error">{st.error}</Alert>}
      {st.loading ? <Loading /> : (
        <>
          {final && v && (
            <Card title="Estado">
              <p><Badge status={v.status} /></p>
              {v.status === "VERIFIED" && <Alert kind="success">Identidade verificada (válida até {formatDate(v.valid_until)}).</Alert>}
              {v.status === "NEEDS_REVIEW" && <Alert kind="info">Os seus documentos estão em revisão manual. Será notificado após a decisão.</Alert>}
              {v.status === "PROCESSING" && <Alert kind="info">A processar…</Alert>}
              {["REJECTED", "EXPIRED"].includes(v.status) && (
                <>
                  <Alert kind="error">{label(v.status)}{v.reason ? `: ${v.reason}` : ""}</Alert>
                  <button onClick={() => void a.run(() => IdentityApi.consent()).then(refresh)}>Recomeçar verificação</button>
                </>
              )}
            </Card>
          )}
          {!v && (
            <Card title="Consentimento">
              <p>Para verificar a sua identidade vamos recolher imagens do seu documento e do seu rosto (dados biométricos).
                São guardadas cifradas, acedidas apenas por revisores autorizados (com registo de auditoria) e eliminadas
                após o prazo de retenção definido.</p>
              <label className="check">
                <input type="checkbox" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
                Autorizo o tratamento dos meus dados biométricos para verificação de identidade.
              </label>
              <button disabled={!accepted || a.busy} onClick={() => void a.run(() => IdentityApi.consent()).then(refresh)}>Continuar</button>
            </Card>
          )}
          {open && v && (
            <Card title="Enviar documentos">
              {a.error && <Alert kind="error">{a.error}</Alert>}
              {fileErr && <Alert kind="error">{fileErr}</Alert>}
              {a.done && <Alert kind="success">{a.done}</Alert>}
              <Select label="Tipo de documento" value={docType} onChange={(e) => setDocType(e.target.value)}>
                <option value="ANGOLA_BI">Bilhete de Identidade (Angola)</option>
                <option value="PASSPORT">Passaporte</option>
                <option value="OTHER">Outro</option>
              </Select>
              {KINDS.map(([kind, text, required]) => (
                <Field key={kind} label={`${text}${required ? " *" : ""}`} hint={v.uploaded.includes(kind) ? "✓ Enviado (escolha outro para substituir)" : "JPEG/PNG, máx. 5 MB, mínimo 400 px"}>
                  <input type="file" accept="image/jpeg,image/png" disabled={a.busy}
                    onChange={(e) => { void onFile(kind, e.target.files?.[0]); e.target.value = ""; }} />
                </Field>
              ))}
              <button disabled={a.busy || !v.uploaded.includes("DOCUMENT_FRONT") || !v.uploaded.includes("SELFIE")}
                onClick={() => void a.run(() => IdentityApi.submit()).then(refresh)}>Submeter para verificação</button>
            </Card>
          )}
        </>
      )}
    </>
  );
}
