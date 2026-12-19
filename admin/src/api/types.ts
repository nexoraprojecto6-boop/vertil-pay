export type Role = "USER" | "OPERATOR" | "ADMIN";
export interface User {
  id: string; email: string; full_name: string; phone: string | null; country: string; status: string;
  identity_status: string; email_verified: boolean; mfa_enabled: boolean; role: Role; created_at: string;
  last_activity_at: string | null;
}
export interface Page<T> { items: T[]; total: number; page: number; page_size: number; pages: number }
export interface TokenPair { access_token: string; refresh_token: string }
export interface AdminIdentity {
  id: string; user_id: string; status: string; reason: string | null; submitted_at: string | null;
  decided_at: string | null; valid_until: string | null; risk_flags: string[]; artifacts: { id: string; kind: string }[];
}
export interface AdminWithdrawal {
  id: string; user_id: string; wallet_id: string; amount: string; currency: string; status: string; reference: string;
  destination_masked: string; risk_score: number; review_reason: string | null; reviewed_by: string | null;
  rejection_reason: string | null; contested_at: string | null; contest_reason: string | null; created_at: string;
}
export interface AdminPayment {
  id: string; reference: string; payer_user_id: string; payer_wallet_id: string; payee_wallet_id: string; amount: string;
  currency: string; status: string; description: string | null; risk_score: number; reason: string | null; created_at: string;
}
export interface FraudAlert {
  id: string; user_id: string; entity_type: string; entity_id: string | null; score: number; decision: string;
  reasons: { code: string; points: number; reason: string }[]; status: string; resolution_note: string | null;
  created_at: string;
}
export interface AuditLog {
  id: string; actor_user_id: string | null; action: string; entity_type: string | null; entity_id: string | null;
  ip_address: string | null; request_id: string | null; details: Record<string, unknown>; created_at: string;
}
export interface Reconciliation {
  id: string; ok: boolean; checked: Record<string, number>; discrepancies: Record<string, unknown>[]; created_at: string;
}
