import { useCallback, useEffect, useState } from "react";
import { P2P, type P2PDispute } from "../api/admin";
import { Alert } from "../components/ui";

const errText = (e: unknown): string => (e instanceof Error ? e.message : "Erro inesperado.");

export function P2PDisputesPage() {
  const [items, setItems] = useState<P2PDispute[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { setItems(await P2P.disputes()); setErr(null); } catch (e) { setErr(errText(e)); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function run(fn: () => Promise<unknown>, msg: string) {
    setBusy(true); setErr(null); setOk(null);
    try { await fn(); setOk(msg); setNote(""); await load(); } catch (e) { setErr(errText(e)); } finally { setBusy(false); }
  }
  return (
    <>
      <h1>Disputas P2P</h1>
      {err && <Alert kind="error">{err}</Alert>}
      {ok && <Alert kind="success">{ok}</Alert>}
      <div className="inline">
        <label>Nota da decisão (opcional)<input value={note} onChange={(e) => setNote(e.target.value)} /></label>
        <button className="ghost" disabled={busy} onClick={() => void run(() => P2P.expire(), "Prazos aplicados.")}>Aplicar prazos (expirar ordens)</button>
      </div>
      <table>
        <thead><tr><th>Ordem</th><th>Valor</th><th>Motivo</th><th>Decisão</th></tr></thead>
        <tbody>
          {items.map((d) => (
            <tr key={d.id}>
              <td>{d.order?.reference ?? d.order_id}<br /><small>{d.order?.type} · {d.order?.status}</small></td>
              <td>{d.order ? `${d.order.usdc_amount} USDC (${d.order.local_amount} ${d.order.currency})` : ""}</td>
              <td>{d.reason}</td>
              <td>
                <button disabled={busy} onClick={() => void run(() => P2P.resolve(d.id, "RELEASE", note), "Ordem concluída: USDC entregue ao comprador.")}>Concluir ordem</button>{" "}
                <button className="ghost" disabled={busy} onClick={() => void run(() => P2P.resolve(d.id, "REFUND", note), "Ordem cancelada: USDC devolvido.")}>Reembolsar</button>
              </td>
            </tr>
          ))}
          {items.length === 0 && <tr><td colSpan={4}>Sem disputas abertas.</td></tr>}
        </tbody>
      </table>
      <p className="muted">“Concluir” entrega o USDC retido ao comprador (o parceiro recebe a comissão). “Reembolsar” cancela e liberta o USDC retido.</p>
    </>
  );
}
