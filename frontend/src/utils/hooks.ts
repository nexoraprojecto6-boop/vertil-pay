import { useCallback, useEffect, useRef, useState } from "react";
import { errorText } from "../api/client";

export function useLoad<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);
  const fnRef = useRef(fn);
  fnRef.current = fn;
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fnRef.current()
      .then((d) => { if (!cancelled) { setData(d); setError(null); } })
      .catch((e) => { if (!cancelled) setError(errorText(e)); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { data, error, loading, reload };
}

/** Executa uma ação assíncrona com estados de envio/erro/sucesso. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const run = useCallback(async <T,>(fn: () => Promise<T>, successMsg?: string): Promise<T | undefined> => {
    setBusy(true); setError(null); setDone(null);
    try {
      const r = await fn();
      if (successMsg) setDone(successMsg);
      return r;
    } catch (e) {
      setError(errorText(e));
      return undefined;
    } finally { setBusy(false); }
  }, []);
  return { busy, error, done, run, reset: () => { setError(null); setDone(null); } };
}
