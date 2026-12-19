import { useState, type ReactNode } from "react";
import { label } from "../utils/labels";

export function Alert({ kind, children }: { kind: "error" | "success" | "info" | "warn"; children: ReactNode }) {
  return <div className={`alert ${kind}`} role={kind === "error" ? "alert" : "status"}>{children}</div>;
}

export function Card({ title, children, actions }: { title?: string; children: ReactNode; actions?: ReactNode }) {
  return (
    <section className="card">
      {(title || actions) && <header><h2>{title}</h2>{actions}</header>}
      {children}
    </section>
  );
}

export function Badge({ status }: { status: string }) {
  const tone = ["COMPLETED", "VERIFIED", "ACTIVE", "RESOLVED", "APPROVED"].includes(status) ? "ok"
    : ["FAILED", "REJECTED", "EXPIRED", "CANCELLED", "REVERSED", "SUSPENDED", "CLOSED", "HOLD"].includes(status) ? "bad" : "wait";
  return <span className={`badge ${tone}`}>{label(status)}</span>;
}

export function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (p: number) => void }) {
  if (pages <= 1) return null;
  return (
    <div className="pager">
      <button className="ghost" disabled={page <= 1} onClick={() => onPage(page - 1)}>← Anterior</button>
      <span>Página {page} de {pages}</span>
      <button className="ghost" disabled={page >= pages} onClick={() => onPage(page + 1)}>Seguinte →</button>
    </div>
  );
}

export const Loading = () => <p className="muted">A carregar…</p>;
export const Short = ({ id }: { id: string | null }) => <span className="mono" title={id ?? ""}>{id ? id.slice(0, 8) : "—"}</span>;

export function Score({ value }: { value: number }) {
  return <span className={`score ${value >= 80 ? "hi" : value >= 40 ? "mid" : ""}`}>{value}</span>;
}

/** Diálogo que pede um motivo obrigatório (mín. 3 caracteres) antes de ações sensíveis. */
export function ReasonDialog({ title, confirmText, danger, onConfirm, onCancel }:
  { title: string; confirmText: string; danger?: boolean; onConfirm: (reason: string) => Promise<void>; onCancel: () => void }) {
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const ok = reason.trim().length >= 3;
  return (
    <div className="modal-bg" role="dialog" aria-modal="true" aria-label={title}>
      <form className="modal" onSubmit={async (e) => { e.preventDefault(); setBusy(true); try { await onConfirm(reason.trim()); } finally { setBusy(false); } }}>
        <h2>{title}</h2>
        <label className="field"><span>Motivo (fica registado na auditoria)</span>
          <textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} maxLength={255} autoFocus required />
        </label>
        <div className="row">
          <button type="button" className="ghost" onClick={onCancel}>Cancelar</button>
          <button className={danger ? "danger" : ""} disabled={!ok || busy}>{busy ? "A enviar…" : confirmText}</button>
        </div>
      </form>
    </div>
  );
}
