"use client";

import { AnimatePresence, motion } from "motion/react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { useApi } from "@/hooks/use-api";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { supabaseBrowser } from "@/lib/supabase/client";
import { PageHeader } from "./AppShell";
import { useWorkspace } from "./workspace";

type Notification = {
  id: string;
  kind: string;
  title: string;
  body: string;
  link: string | null;
  due_at: string | null;
  read_at: string | null;
  created_at: string;
};

const KIND_TONE: Record<string, string> = {
  obligation_due: "bg-blue",
  fx_alert: "bg-warning",
  compliance: "bg-negative",
  reminder: "bg-positive",
  document: "bg-fg-muted",
};

export function InboxPage() {
  const t = useTranslations("inbox");
  const { me } = useWorkspace();
  const { data, reload, mutate } = useApi<Notification[]>("/notifications");
  const [live, setLive] = useState(false);
  const [busy, setBusy] = useState(false);

  // New rows arrive over Supabase Realtime (RLS limits the stream to this user).
  useEffect(() => {
    if (!me) return;
    const supabase = supabaseBrowser();
    const channel = supabase
      .channel(`notifications:${me.profile.id}`)
      .on(
        "postgres_changes",
        { event: "INSERT", schema: "public", table: "notifications", filter: `user_id=eq.${me.profile.id}` },
        () => void reload(),
      )
      .subscribe((status: string) => setLive(status === "SUBSCRIBED"));
    return () => {
      void supabase.removeChannel(channel);
    };
  }, [me, reload]);

  async function refresh() {
    setBusy(true);
    try {
      await api("/notifications/refresh", { method: "POST" });
      await reload();
    } finally {
      setBusy(false);
    }
  }

  async function markRead(id: string) {
    await api(`/notifications/${id}/read`, { method: "POST" });
    if (data) mutate(data.map((n) => (n.id === id ? { ...n, read_at: new Date().toISOString() } : n)));
  }

  async function markAll() {
    await api("/notifications/read-all", { method: "POST" });
    await reload();
  }

  return (
    <div>
      <PageHeader
        kicker={t("kicker")}
        title={t("title")}
        body={t("body")}
        actions={
          <>
            {live && (
              <span className="flex items-center gap-2 self-center text-[11px] text-positive">
                <span className="size-1.5 animate-pulse rounded-full bg-positive" /> {t("live")}
              </span>
            )}
            <Button variant="outline" size="sm" onClick={markAll}>
              {t("markAll")}
            </Button>
            <Button size="sm" onClick={refresh} disabled={busy}>
              {t("refresh")}
            </Button>
          </>
        }
      />
      <div className="px-5 py-6 md:px-10">
        {!data?.length ? (
          <p className="py-16 text-center text-[14px] text-fg-faint">{t("empty")}</p>
        ) : (
          <ul className="divide-y divide-line border-y border-line">
            <AnimatePresence initial={false}>
              {data.map((n) => (
                <motion.li
                  key={n.id}
                  layout
                  initial={{ opacity: 0, y: -8 }}
                  animate={{ opacity: 1, y: 0 }}
                  className={cn("grid grid-cols-[auto_1fr_auto] items-start gap-4 py-5", n.read_at && "opacity-55")}
                >
                  <span className={cn("mt-2 size-2 rounded-full", KIND_TONE[n.kind] ?? "bg-fg-muted")} />
                  <div className="min-w-0">
                    <p className="text-[11px] uppercase tracking-[0.14em] text-fg-faint">
                      {t(`kinds.${n.kind}` as never)}
                      {n.due_at && <span className="num ml-2 font-mono normal-case tracking-normal">· {n.due_at}</span>}
                    </p>
                    <p className="mt-1 text-[15px] text-fg">{n.title}</p>
                    <p className="mt-1 text-[13px] leading-relaxed text-fg-muted">{n.body}</p>
                  </div>
                  <div className="flex flex-col items-end gap-2 text-[12px]">
                    {n.link && (
                      <Link href={n.link.replace(/^\/(en|hi)/, "")} onClick={() => void markRead(n.id)} className="text-blue hover:text-blue-soft">
                        {t("open")} →
                      </Link>
                    )}
                    {!n.read_at && (
                      <button onClick={() => void markRead(n.id)} className="text-fg-faint hover:text-fg" aria-label="Mark read">
                        ✓
                      </button>
                    )}
                  </div>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
        )}
      </div>
    </div>
  );
}
