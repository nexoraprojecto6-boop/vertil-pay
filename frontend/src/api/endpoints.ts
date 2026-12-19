import { api } from "./client";
import type { Deposit, Identity, MfaSetup, Page, Payment, SessionInfo, TokenPair, Transaction, User, Wallet,
  Withdrawal } from "./types";

export const AuthApi = {
  register: (b: { email: string; password: string; full_name: string; phone?: string; country: string }) =>
    api<{ message: string }>("/auth/register", { method: "POST", body: b, auth: false }),
  verifyEmail: (token: string) => api<{ message: string }>("/auth/verify-email", { method: "POST", body: { token }, auth: false }),
  login: (b: { email: string; password: string; mfa_code?: string }) =>
    api<TokenPair>("/auth/login", { method: "POST", body: b, auth: false }),
  logout: () => api<{ message: string }>("/auth/logout", { method: "POST" }),
  forgot: (email: string) => api<{ message: string }>("/auth/password/forgot", { method: "POST", body: { email }, auth: false }),
  reset: (token: string, new_password: string) =>
    api<{ message: string }>("/auth/password/reset", { method: "POST", body: { token, new_password }, auth: false }),
  changePassword: (current_password: string, new_password: string) =>
    api<{ message: string }>("/auth/password/change", { method: "POST", body: { current_password, new_password } }),
  mfaSetup: () => api<MfaSetup>("/auth/mfa/setup", { method: "POST" }),
  mfaEnable: (code: string) => api<{ message: string }>("/auth/mfa/enable", { method: "POST", body: { code } }),
};

export const UserApi = {
  me: () => api<User>("/users/me"),
  update: (b: { full_name?: string; phone?: string }) => api<User>("/users/me", { method: "PATCH", body: b }),
  sessions: () => api<SessionInfo[]>("/users/me/sessions"),
  revokeSession: (id: string) => api<{ message: string }>(`/users/me/sessions/${id}`, { method: "DELETE" }),
};

export const WalletApi = {
  list: () => api<Wallet[]>("/wallets"),
  create: (currency: string) => api<Wallet>("/wallets", { method: "POST", body: { currency } }),
};

export const DepositApi = {
  create: (b: { wallet_id: string; amount: string }, key: string) =>
    api<Deposit>("/deposits", { method: "POST", body: b, idempotencyKey: key }),
  get: (id: string) => api<Deposit>(`/deposits/${id}`),
};

export const WithdrawalApi = {
  create: (b: { wallet_id: string; amount: string; iban: string; holder_name: string }, key: string) =>
    api<Withdrawal>("/withdrawals", { method: "POST", body: b, idempotencyKey: key }),
  list: (page = 1) => api<Page<Withdrawal>>("/withdrawals", { query: { page, page_size: 10 } }),
  cancel: (id: string) => api<Withdrawal>(`/withdrawals/${id}/cancel`, { method: "POST" }),
  contest: (id: string, reason: string) => api<Withdrawal>(`/withdrawals/${id}/contest`, { method: "POST", body: { reason } }),
};

export const PaymentApi = {
  create: (b: { from_wallet_id: string; to_wallet_id: string; amount: string; description?: string }, key: string) =>
    api<Payment>("/payments", { method: "POST", body: b, idempotencyKey: key }),
};

export const TransactionApi = {
  list: (q: { page?: number; wallet_id?: string; type?: string; status?: string; date_from?: string; date_to?: string }) =>
    api<Page<Transaction>>("/transactions", { query: { page_size: 15, ...q } }),
};

export const IdentityApi = {
  status: () => api<Identity | null>("/identity/status"),
  consent: () => api<Identity>("/identity/consent", { method: "POST", body: { accepted: true } }),
  upload: (kind: string, file: File, documentType: string) => {
    const f = new FormData();
    f.append("kind", kind);
    f.append("document_type", documentType);
    f.append("file", file);
    return api<Identity>("/identity/documents", { method: "POST", form: f });
  },
  submit: () => api<Identity>("/identity/submit", { method: "POST" }),
};
