/** Formatação do USDC e das moedas locais. Não usa Intl "currency" porque "USDC" não é um código ISO válido. */
export function fmtNum(v: string | number, digits = 2): string {
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  return new Intl.NumberFormat("pt-PT", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(n);
}
export const fmtUsdc = (v: string | number): string => `${fmtNum(v)} USDC`;
export const fmtLocal = (v: string | number, code: string): string => `${fmtNum(v)} ${code}`;

const KEY = "vertil.display";
export function getDisplayCurrency(): string {
  try { return localStorage.getItem(KEY) ?? ""; } catch { return ""; }
}
export function setDisplayCurrency(code: string): void {
  try { if (code) localStorage.setItem(KEY, code); else localStorage.removeItem(KEY); } catch { /* ignorar */ }
}
export function newKey(): string { return crypto.randomUUID(); }

const STATUS: Record<string, string> = {
  OPEN: "À procura de parceiro", ASSIGNED: "Aceite", PAID: "Pago, a aguardar confirmação", COMPLETED: "Concluída",
  CANCELLED: "Cancelada", EXPIRED: "Expirada", DISPUTED: "Em disputa", APPLIED: "Candidatura em análise",
  ACTIVE: "Ativo", REJECTED: "Rejeitado", SUSPENDED: "Suspenso",
};
export const statusText = (s: string): string => STATUS[s] ?? s;
export const TERMINAL = ["COMPLETED", "CANCELLED", "EXPIRED"];

/** Converte linhas "Chave: valor" num objeto (dados de pagamento). */
export function parseDetails(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  text.split("\n").map((l) => l.trim()).filter(Boolean).forEach((line, i) => {
    const idx = line.indexOf(":");
    if (idx > 0) out[line.slice(0, idx).trim()] = line.slice(idx + 1).trim();
    else out[`linha ${i + 1}`] = line;
  });
  return out;
}
