import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from "react";
import type { Wallet } from "../api/types";
import { formatMoney } from "../utils/money";

export function Alert({ kind, children }: { kind: "error" | "success" | "info" | "warn"; children: ReactNode }) {
  return <div className={`alert ${kind}`} role={kind === "error" ? "alert" : "status"}>{children}</div>;
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <small>{hint}</small>}
    </label>
  );
}

export function Input({ label, hint, ...p }: InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }) {
  return <Field label={label} hint={hint}><input {...p} /></Field>;
}

export function Select({ label, children, ...p }: SelectHTMLAttributes<HTMLSelectElement> & { label: string }) {
  return <Field label={label}><select {...p}>{children}</select></Field>;
}

export function WalletSelect({ wallets, value, onChange, label = "Carteira" }:
  { wallets: Wallet[]; value: string; onChange: (id: string) => void; label?: string }) {
  return (
    <Select label={label} value={value} onChange={(e) => onChange(e.target.value)} required>
      {wallets.map((w) => (
        <option key={w.id} value={w.id}>{w.currency} — disponível {formatMoney(w.available_balance, w.currency)}</option>
      ))}
    </Select>
  );
}

const LABELS: Record<string, string> = {
  PENDING: "Pendente", COMPLETED: "Concluído", FAILED: "Falhado", EXPIRED: "Expirado", PENDING_REVIEW: "Em revisão",
  PROCESSING: "A processar", REJECTED: "Recusado", CANCELLED: "Cancelado", REVERSED: "Revertido", ACTIVE: "Ativa",
  VERIFIED: "Verificada", NOT_STARTED: "Não iniciada", NEEDS_REVIEW: "Em revisão manual", FROZEN: "Congelada",
  DEPOSIT: "Depósito", WITHDRAWAL: "Levantamento", PAYMENT_SENT: "Pagamento enviado", PAYMENT_RECEIVED: "Pagamento recebido",
};
export const label = (s: string) => LABELS[s] ?? s;

export function Badge({ status }: { status: string }) {
  const tone = ["COMPLETED", "VERIFIED", "ACTIVE"].includes(status) ? "ok"
    : ["FAILED", "REJECTED", "EXPIRED", "CANCELLED", "REVERSED"].includes(status) ? "bad" : "wait";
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

export function Loading() { return <p className="muted">A carregar…</p>; }

export function Card({ title, children, actions }: { title?: string; children: ReactNode; actions?: ReactNode }) {
  return (
    <section className="card">
      {(title || actions) && <header><h2>{title}</h2>{actions}</header>}
      {children}
    </section>
  );
}
