"use client";

import { createContext, use, useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { useRouter } from "@/i18n/navigation";
import { api, ApiError } from "@/lib/api/client";
import type { MeResponse, Overview } from "@/lib/api/models";

type Workspace = {
  me: MeResponse | null;
  overview: Overview | null;
  error: string | null;
  loading: boolean;
  refresh: () => Promise<void>;
};

const WorkspaceContext = createContext<Workspace | null>(null);

type Loaded =
  | { kind: "ok"; me: MeResponse; overview: Overview }
  | { kind: "redirect"; to: Parameters<ReturnType<typeof useRouter>["replace"]>[0] }
  | { kind: "error"; message: string };

async function loadWorkspace(): Promise<Loaded> {
  try {
    const me = await api<MeResponse>("/me");
    if (!me.profile.onboarding_completed) {
      return { kind: "redirect", to: { pathname: "/onboarding", query: me.profile.segment ? { segment: me.profile.segment } : {} } };
    }
    return { kind: "ok", me, overview: await api<Overview>("/finance/overview") };
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return { kind: "redirect", to: "/sign-in" };
    return { kind: "error", message: (e as Error).message };
  }
}

/** Loads the signed-in user's profile and deterministic overview once for every workspace page. */
export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [me, setMe] = useState<MeResponse | null>(null);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  // Fetching is separate from applying so the mount effect only sets state from a callback.
  const apply = useCallback(
    (result: Loaded) => {
      if (result.kind === "redirect") {
        router.replace(result.to);
        return;
      }
      if (result.kind === "ok") {
        setMe(result.me);
        setOverview(result.overview);
        setError(null);
      } else {
        setError(result.message);
      }
      setLoading(false);
    },
    [router],
  );

  const refresh = useCallback(async () => apply(await loadWorkspace()), [apply]);

  useEffect(() => {
    let alive = true;
    void loadWorkspace().then((r) => alive && apply(r));
    return () => {
      alive = false;
    };
  }, [apply]);

  const value = useMemo(() => ({ me, overview, error, loading, refresh }), [me, overview, error, loading, refresh]);
  return <WorkspaceContext value={value}>{children}</WorkspaceContext>;
}

export function useWorkspace() {
  const ctx = use(WorkspaceContext);
  if (!ctx) throw new Error("useWorkspace must be used inside WorkspaceProvider");
  return ctx;
}
