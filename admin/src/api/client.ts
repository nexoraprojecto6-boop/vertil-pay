/**
 * Cliente HTTP do painel. Por segurança NADA é persistido no browser: access e refresh token vivem só em memória
 * (recarregar a página exige novo login). O refresh roda a cada uso (single-flight).
 */
import type { TokenPair } from "./types";

const BASE: string = import.meta.env.VITE_API_BASE ?? "/api/v1";
let access: string | null = null;
let refresh: string | null = null;
let refreshing: Promise<boolean> | null = null;
let onExpired: (() => void) | null = null;

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public requestId?: string) { super(message); }
}

export const tokens = {
  set(p: TokenPair) { access = p.access_token; refresh = p.refresh_token; },
  clear() { access = null; refresh = null; },
  has: () => refresh !== null,
};
export function setExpiredHandler(fn: () => void) { onExpired = fn; }

async function doRefresh(): Promise<boolean> {
  if (!refresh) return false;
  refreshing ??= (async () => {
    try {
      const res = await fetch(`${BASE}/auth/refresh`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!res.ok) { tokens.clear(); return false; }
      tokens.set((await res.json()) as TokenPair);
      return true;
    } catch { return false; } finally { refreshing = null; }
  })();
  return refreshing;
}

interface Opts { method?: "GET" | "POST" | "PATCH" | "DELETE"; body?: unknown; query?: Record<string, string | number | undefined>; auth?: boolean }

async function send(path: string, o: Opts, retried: boolean): Promise<Response> {
  const { method = "GET", body, query, auth = true } = o;
  const qs = query ? new URLSearchParams(Object.entries(query).filter(([, v]) => v !== undefined && v !== "")
    .map(([k, v]) => [k, String(v)])).toString() : "";
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth && access) headers.Authorization = `Bearer ${access}`;
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}${qs ? `?${qs}` : ""}`, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  } catch { throw new ApiError(0, "NETWORK_ERROR", "Sem ligação ao servidor."); }
  if (res.status === 401 && auth && !retried && tokens.has()) {
    if (await doRefresh()) return send(path, o, true);
    onExpired?.();
  }
  return res;
}

async function fail(res: Response): Promise<never> {
  let e: { error?: { code?: string; message?: string; request_id?: string } } | null = null;
  try { e = await res.json(); } catch { /* corpo não-JSON */ }
  throw new ApiError(res.status, e?.error?.code ?? "HTTP_ERROR", e?.error?.message ?? `Erro ${res.status}`, e?.error?.request_id);
}

export async function api<T>(path: string, o: Opts = {}): Promise<T> {
  const res = await send(path, o, false);
  if (!res.ok) return fail(res);
  const text = await res.text();
  return (text ? JSON.parse(text) : null) as T;
}

/** Descarrega um ficheiro binário autenticado (imagens de identidade) como Blob. */
export async function apiBlob(path: string): Promise<Blob> {
  const res = await send(path, {}, false);
  if (!res.ok) return fail(res);
  return res.blob();
}

export function errorText(e: unknown): string {
  return e instanceof ApiError ? `${e.message}${e.requestId ? ` (ref. ${e.requestId.slice(0, 8)})` : ""}` : "Ocorreu um erro inesperado.";
}
