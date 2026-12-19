/** Dinheiro: valores chegam da API como strings Decimal e NUNCA são convertidos para number. */
export function formatMoney(value: string, currency: string): string {
  const negative = value.startsWith("-");
  const [intPart, frac = ""] = value.replace("-", "").split(".");
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return `${negative ? "-" : ""}${grouped},${(frac + "00").slice(0, 2)} ${currency}`;
}

export const AMOUNT_RE = /^\d{1,16}(\.\d{1,2})?$/;

/** Aceita vírgula ou ponto; devolve string válida ou null. */
export function parseAmountInput(raw: string): string | null {
  const v = raw.trim().replace(",", ".");
  return AMOUNT_RE.test(v) && Number(v) > 0 ? v : null;
}

export function formatDate(iso: string | null | undefined): string {
  return iso ? new Date(iso).toLocaleString("pt-PT") : "—";
}

export function newIdempotencyKey(): string {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  const b = new Uint8Array(16);
  globalThis.crypto.getRandomValues(b);
  return Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
}
