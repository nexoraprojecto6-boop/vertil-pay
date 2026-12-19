import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Auth } from "../api/admin";
import { setExpiredHandler, tokens } from "../api/client";
import type { User } from "../api/types";

const IDLE_MS = Number(import.meta.env.VITE_IDLE_MINUTES ?? 15) * 60_000;
const STAFF = ["OPERATOR", "ADMIN"];

interface AuthState {
  user: User | null;
  login: (email: string, password: string, mfa?: string) => Promise<void>;
  logout: (reason?: string) => Promise<void>;
  notice: string | null;
}
const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const timer = useRef<number | undefined>(undefined);

  const logout = useCallback(async (reason?: string) => {
    try { if (tokens.has()) await Auth.logout(); } catch { /* sessão já expirada */ }
    tokens.clear();
    setUser(null);
    setNotice(reason ?? null);
  }, []);

  useEffect(() => { setExpiredHandler(() => { tokens.clear(); setUser(null); setNotice("Sessão expirada. Inicie sessão novamente."); }); }, []);

  // Terminar sessão por inatividade.
  useEffect(() => {
    if (!user) return;
    const reset = () => {
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => void logout("Sessão terminada por inatividade."), IDLE_MS);
    };
    const events = ["mousemove", "keydown", "click", "scroll", "touchstart"] as const;
    events.forEach((e) => window.addEventListener(e, reset, { passive: true }));
    reset();
    return () => { events.forEach((e) => window.removeEventListener(e, reset)); window.clearTimeout(timer.current); };
  }, [user, logout]);

  const login = useCallback(async (email: string, password: string, mfa?: string) => {
    tokens.set(await Auth.login(email, password, mfa));
    const me = await Auth.me();
    if (!STAFF.includes(me.role)) {  // o servidor já nega os endpoints; aqui evitamos entrar numa UI inútil
      await logout();
      throw new Error("NOT_STAFF");
    }
    setNotice(null);
    setUser(me);
  }, [logout]);

  const value = useMemo(() => ({ user, login, logout, notice }), [user, login, logout, notice]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth fora do AuthProvider");
  return v;
}
