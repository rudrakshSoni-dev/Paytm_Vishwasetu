"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api/client";

type State<T> = { data: T | undefined; error: Error | undefined; loading: boolean };

const cache = new Map<string, unknown>();

/** Minimal SWR-style GET hook with an in-memory cache shared across components. */
export function useApi<T>(path: string | null, opts: { auth?: boolean; cacheKey?: string } = {}) {
  const key = opts.cacheKey ?? path;
  const [state, setState] = useState<State<T>>(() => ({
    data: key ? (cache.get(key) as T | undefined) : undefined,
    error: undefined,
    loading: Boolean(path) && !(key && cache.has(key)),
  }));
  const mounted = useRef(true);

  const load = useCallback(async () => {
    if (!path) return;
    setState((s) => ({ ...s, loading: !s.data }));
    try {
      const data = await api<T>(path, { auth: opts.auth ?? true });
      if (key) cache.set(key, data);
      if (mounted.current) setState({ data, error: undefined, loading: false });
    } catch (error) {
      if (mounted.current) setState((s) => ({ ...s, error: error as Error, loading: false }));
    }
  }, [path, key, opts.auth]);

  useEffect(() => {
    mounted.current = true;
    void load();
    return () => {
      mounted.current = false;
    };
  }, [load]);

  const mutate = useCallback(
    (data: T) => {
      if (key) cache.set(key, data);
      setState({ data, error: undefined, loading: false });
    },
    [key],
  );

  return { ...state, reload: load, mutate };
}
