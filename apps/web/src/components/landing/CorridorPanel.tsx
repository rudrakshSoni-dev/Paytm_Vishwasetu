"use client";

import { AnimatePresence, motion } from "motion/react";
import { useLocale, useTranslations } from "next-intl";
import { Line, LineChart, ResponsiveContainer, YAxis } from "recharts";
import { globeActions, useGlobe } from "@/components/globe/globe-store";
import { SimulatedBadge } from "@/components/ui/SimulatedBadge";
import { useApi } from "@/hooks/use-api";
import { Link } from "@/i18n/navigation";
import type { CorridorsResponse, RuleOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { CORRIDOR_CONTENT } from "@/lib/corridor-content";
import { corridorByCity } from "@/lib/corridors";
import { formatPct, formatRate } from "@/lib/format";

export function CorridorPanel({ className }: { className?: string }) {
  const cityId = useGlobe((s) => s.selectedCity);
  const corridor = cityId ? corridorByCity(cityId) : undefined;
  const t = useTranslations("corridor");
  const tc = useTranslations("common");
  const locale = useLocale() as "en" | "hi";
  const { data: fx } = useApi<CorridorsResponse>("/fx/corridors", { auth: false });
  const { data: rules } = useApi<{ rules: RuleOut[] }>("/rules", { auth: false });

  const live = fx?.corridors.find((c) => c.currency === corridor?.currency);
  const content = corridor ? CORRIDOR_CONTENT[corridor.currency] : undefined;
  const change = live ? Number(live.change_30d_pct) : 0;

  return (
    <AnimatePresence>
      {corridor && content && (
        <motion.aside
          key={corridor.currency}
          initial={{ opacity: 0, y: 24, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 16, scale: 0.98 }}
          transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
          className={cn("glass w-[min(92vw,380px)] rounded-2xl p-5 shadow-2xl shadow-black/40", className)}
          aria-label={t("title", { city: corridor.hub.name })}
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="num font-mono text-[11px] text-blue">INR → {corridor.currency}</p>
              <h3 className="mt-1 font-serif text-2xl leading-tight">
                {t("title", { city: locale === "hi" ? corridor.hub.nameHi : corridor.hub.name })}
              </h3>
            </div>
            <button
              type="button"
              onClick={() => globeActions.select(null)}
              className="-mr-1 -mt-1 rounded-full p-1.5 text-fg-faint transition-colors hover:bg-white/5 hover:text-fg"
              aria-label={tc("close")}
            >
              <svg viewBox="0 0 16 16" className="size-4" fill="none" aria-hidden>
                <path d="m4 4 8 8m0-8-8 8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
              </svg>
            </button>
          </div>

          <div className="mt-5 flex items-end justify-between gap-4 border-y border-line py-4">
            <div>
              <p className="text-[11px] text-fg-faint">{t("rate")}</p>
              <p className="num mt-1 font-serif text-[2rem] leading-none">
                {live ? `₹${formatRate(live.rate)}` : "—"}
              </p>
              <p className={cn("num mt-1.5 text-[11px]", change >= 0 ? "text-negative" : "text-positive")}>
                {live ? `${formatPct(change)} · ${tc("change30d")}` : tc("loading")}
              </p>
            </div>
            <div className="h-12 w-28">
              {live && (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={live.sparkline.map((v, i) => ({ i, v: Number(v) }))}>
                    <YAxis hide domain={["dataMin", "dataMax"]} />
                    <Line dataKey="v" stroke="#00baf2" strokeWidth={1.5} dot={false} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>
          <div className="mt-2 flex justify-end">
            <SimulatedBadge label={tc("simulatedRate")} />
          </div>

          <div className="mt-3 grid grid-cols-2 gap-4 text-[12px]">
            <List title={t("student")} items={content.student.map((s) => s[locale])} />
            <List title={t("nri")} items={content.nri.map((s) => s[locale])} />
          </div>

          <div className="mt-5">
            <p className="text-[11px] text-fg-faint">{t("rules")}</p>
            <ul className="mt-2 flex flex-wrap gap-1.5">
              {content.rules.map((id) => {
                const rule = rules?.rules.find((r) => r.id === id);
                return (
                  <li key={id}>
                    <a
                      href={rule?.source_url}
                      target="_blank"
                      rel="noreferrer"
                      title={rule?.title}
                      className="num inline-block rounded-md border border-line px-2 py-1 font-mono text-[10px] text-fg-muted transition-colors hover:border-blue/50 hover:text-fg"
                    >
                      {id}
                    </a>
                  </li>
                );
              })}
            </ul>
          </div>

          <Link
            href={{ pathname: "/sign-up", query: { corridor: corridor.currency } }}
            className="mt-6 flex items-center justify-between rounded-xl bg-blue px-4 py-3 text-sm font-medium text-ink-950 transition-colors hover:bg-blue-soft"
          >
            {t("openInApp")}
            <span aria-hidden>→</span>
          </Link>
        </motion.aside>
      )}
    </AnimatePresence>
  );
}

function List({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <p className="text-[11px] text-fg-faint">{title}</p>
      <ul className="mt-2 space-y-1.5 text-fg/85">
        {items.map((i) => (
          <li key={i} className="leading-snug">
            {i}
          </li>
        ))}
      </ul>
    </div>
  );
}
