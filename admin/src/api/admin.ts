import { api, apiBlob } from "./client";
import type { AdminIdentity, AdminPayment, AdminWithdrawal, AuditLog, FraudAlert, Page, Reconciliation, Role, TokenPair,
  User } from "./types";

type Q = Record<string, string | number | undefined>;

export const Auth = {
  login: (email: string, password: string, mfa_code?: string) =>
    api<TokenPair>("/auth/login", { method: "POST", auth: false, body: { email, password, ...(mfa_code ? { mfa_code } : {}) } }),
  logout: () => api<unknown>("/auth/logout", { method: "POST" }),
  me: () => api<User>("/users/me"),
};

export const Admin = {
  users: (q: Q) => api<Page<User>>("/admin/users", { query: q }),
  setStatus: (id: string, status: string, reason: string) =>
    api<User>(`/admin/users/${id}/status`, { method: "PATCH", body: { status, reason } }),
  setRole: (id: string, role: Role) => api<User>(`/admin/users/${id}/role`, { method: "PATCH", body: { role } }),

  identityPending: () => api<AdminIdentity[]>("/admin/identity/pending"),
  reviewIdentity: (id: string, decision: "APPROVED" | "REJECTED", reason: string) =>
    api<AdminIdentity>(`/admin/identity/${id}/review`, { method: "POST", body: { decision, reason } }),
  artifact: (vid: string, aid: string) => apiBlob(`/admin/identity/${vid}/artifacts/${aid}`),

  withdrawals: (q: Q) => api<Page<AdminWithdrawal>>("/admin/withdrawals", { query: q }),
  approveWithdrawal: (id: string) => api<unknown>(`/admin/withdrawals/${id}/approve`, { method: "POST" }),
  rejectWithdrawal: (id: string, reason: string) => api<unknown>(`/admin/withdrawals/${id}/reject`, { method: "POST", body: { reason } }),

  payments: (q: Q) => api<Page<AdminPayment>>("/admin/payments", { query: q }),
  approvePayment: (id: string) => api<unknown>(`/admin/payments/${id}/approve`, { method: "POST" }),
  rejectPayment: (id: string, reason: string) => api<unknown>(`/admin/payments/${id}/reject`, { method: "POST", body: { reason } }),
  reversePayment: (id: string, reason: string) => api<unknown>(`/admin/payments/${id}/reverse`, { method: "POST", body: { reason } }),

  alerts: (q: Q) => api<Page<FraudAlert>>("/admin/fraud-alerts", { query: q }),
  resolveAlert: (id: string, note: string) => api<FraudAlert>(`/admin/fraud-alerts/${id}/resolve`, { method: "POST", body: { note } }),

  audit: (q: Q) => api<Page<AuditLog>>("/admin/audit-logs", { query: q }),
  reconcile: () => api<Reconciliation>("/admin/reconciliation/run", { method: "POST" }),
};
