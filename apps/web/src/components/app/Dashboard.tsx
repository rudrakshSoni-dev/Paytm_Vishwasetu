"use client";

import { motion } from "motion/react";
import dynamic from "next/dynamic";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useMemo } from "react";
import { Area, AreaChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { globeActions } from "@/components/globe/globe-store";
import { SimulatedBadge } from "@/components/ui/SimulatedBadge";
import { NumberTicker } from "@/components/ui/NumberTicker";
import { buttonClass } from "@/components/ui/Button";
import { useApi } from "@/hooks/use-api";
import { Link } from "@/i18n/navigation";
import type { CalendarItem, Overview, Profile } from "@/lib/api/models";
import type { RuleOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { corridorByCurrency } from "@/lib/corridors";
import { formatCompactMoney, formatInrCompact, formatMoney } from "@/lib/format";
import { PageHeader } from "./AppShell";
import { useWorkspace } from "./workspace";

const FinancialGlobe = dynamic(() => import("@/components/globe/FinancialGlobe").then((m) => m.FinancialGlobe), {
  ssr: false,
});

const DAY = 864e5;

export function Dashboard() {
  const t = useTranslations("app");
  const tc = useTranslations("common");
  const locale = useLocale();
  const { me, overview, loading, error } = useWorkspace();

  if (loading || !me || !overview) {
    return <div className="px-5 py-16 text-fg-faint md:px-10">{error ?? tc("loading")}</div>;
  }
  const profile = me.profile;
  const name = (profile.full_name ?? "").split(" ")[0] || "there";
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "morning" : hour < 17 ? "afternoon" : "evening";
  const next30 = overview.upcoming.filter((i) => daysUntil(i.due_date) <= 30);
  const due30 = next30.reduce((s, i) => s + Number(i.amount_inr), 0);
  const runway = overview.cashflow.runway_months;

  return (
    <div>
      <PageHeader
        kicker={new Intl.DateTimeFormat(locale === "hi" ? "hi-IN" : "en-GB", { weekday: "long", day: "numeric", month: "long" }).format(new Date())}
        title={t(`greeting.${greeting}`, { name })}
        body={
          <p>
            {t("status", { amount: formatInrCompact(due30), count: next30.length })}{" "}
            {runway ? t("statusRunway", { months: runway }) : t("statusHealthy")}
          </p>
        }
        actions={<SimulatedBadge label={tc("simulatedRate")} />}
      />
      <div className="grid gap-px bg-line lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <div className="flex flex-col gap-px bg-line [&>*:last-child]:flex-1">
          <NextUp items={overview.upcoming} />
          <RunwayChart overview={overview} />
        </div>
        <div className="flex flex-col gap-px bg-line [&>*:last-child]:flex-1">
          <CorridorPanel overview={overview} profile={profile} />
          {profile.segment === "nri" ? <NriPanel overview={overview} profile={profile} /> : <StudentPanel overview={overview} profile={profile} />}
          <Exposure overview={overview} />
        </div>
      </div>
    </div>
  );
}

function daysUntil(iso: string) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return Math.round((new Date(iso + "T00:00:00").getTime() - today.getTime()) / DAY);
}

function Section({ title, body, children, className, aside }: { title: string; body?: string; children: React.ReactNode; className?: string; aside?: React.ReactNode }) {
  return (
    <section className={cn("bg-ink-950 px-5 py-8 md:px-10", className)}>
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="font-serif text-[1.6rem] leading-tight">{title}</h2>
          {body && <p className="mt-1.5 max-w-[36rem] text-[13px] text-fg-faint">{body}</p>}
        </div>
        {aside}
      </div>
      <div className="mt-6">{children}</div>
    </section>
  );
}

function NextUp({ items }: { items: CalendarItem[] }) {
  const t = useTranslations("app");
  const te = useTranslations("enums");
  const locale = useLocale();
  return (
    <Section title={t("nextUp")} body={t("nextUpBody")}>
      {items.length === 0 ? (
        <p className="text-[14px] text-fg-faint">{t("nothingDue")}</p>
      ) : (
        <ul className="divide-y divide-line border-y border-line">
          {items.slice(0, 7).map((i, idx) => {
            const d = daysUntil(i.due_date);
            const date = new Date(i.due_date + "T00:00:00");
            return (
              <motion.li
                key={`${i.obligation_id}-${i.due_date}`}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.04, duration: 0.4 }}
                className="group grid grid-cols-[52px_1fr_auto] items-center gap-4 py-4"
              >
                <div className="text-center leading-none">
                  <p className="font-serif text-[1.7rem]">{date.getDate()}</p>
                  <p className="mt-1 text-[10px] uppercase tracking-[0.14em] text-fg-faint">
                    {new Intl.DateTimeFormat(locale === "hi" ? "hi-IN" : "en-GB", { month: "short" }).format(date)}
                  </p>
                </div>
                <div className="min-w-0">
                  <p className="truncate text-[15px] text-fg">{i.label}</p>
                  <p className="mt-0.5 truncate text-[12px] text-fg-faint">
                    {te(`category.${i.category}`)} · {te(`direction.${i.direction}`)} ·{" "}
                    <span className={d < 0 ? "text-negative" : d <= 7 ? "text-warning" : ""}>{d < 0 ? t("overdue") : t("dueIn", { days: d })}</span>
                  </p>
                </div>
                <div className="text-right">
                  <p className="num text-[15px]">{formatMoney(i.amount, i.currency, locale)}</p>
                  {i.currency !== "INR" && <p className="num text-[12px] text-fg-faint">{formatMoney(i.amount_inr, "INR", locale)}</p>}
                  <div className="mt-2 flex justify-end gap-3 text-[12px] opacity-100 transition-opacity md:opacity-0 md:group-hover:opacity-100 md:group-focus-within:opacity-100">
                    <Link href={{ pathname: "/app/planner", query: { q: `Plan my ${i.label} due ${i.due_date}` } }} className="text-fg-muted hover:text-fg">
                      {t("ask")}
                    </Link>
                    {i.direction !== "india_local" && i.direction !== "abroad_local" && (
                      <Link href={{ pathname: "/app/payments", query: { obligation: i.obligation_id } }} className="text-blue hover:text-blue-soft">
                        {t("prepare")} →
                      </Link>
                    )}
                  </div>
                </div>
              </motion.li>
            );
          })}
        </ul>
      )}
    </Section>
  );
}

function RunwayChart({ overview }: { overview: Overview }) {
  const t = useTranslations("app");
  const locale = useLocale();
  const base = overview.base_currency;
  const data = useMemo(() => {
    const income = Number(overview.cashflow.monthly_income);
    const fmt = new Intl.DateTimeFormat(locale === "hi" ? "hi-IN" : "en-GB", { month: "short" });
    // Running balance: savings, plus each month's income, minus that month's scheduled obligations.
    return overview.calendar.reduce<{ month: string; balance: number; outflow: number }[]>((rows, m) => {
      const prev = rows.at(-1)?.balance ?? Number(overview.cashflow.savings);
      const [y, mo] = m.month.split("-").map(Number);
      rows.push({
        month: fmt.format(new Date(y, mo - 1, 1)),
        balance: Math.round(prev + income - Number(m.total_base)),
        outflow: Number(m.total_base),
      });
      return rows;
    }, []);
  }, [overview, locale]);
  const min = Math.min(...data.map((d) => d.balance));

  return (
    <Section title={t("runwayTitle")} body={t("runwayBody")}>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 8, right: 0, bottom: 0, left: 0 }}>
            <defs>
              <linearGradient id="balanceFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#00baf2" stopOpacity={0.35} />
                <stop offset="100%" stopColor="#00baf2" stopOpacity={0} />
              </linearGradient>
            </defs>
            <XAxis dataKey="month" tickLine={false} axisLine={{ stroke: "rgb(148 170 220 / 0.15)" }} tick={{ fill: "#5d6987", fontSize: 11 }} />
            <YAxis
              orientation="right"
              tickLine={false}
              axisLine={false}
              width={64}
              tick={{ fill: "#5d6987", fontSize: 10 }}
              tickFormatter={(v: number) => formatCompactMoney(v, base, locale)}
            />
            {min < 0 && <ReferenceLine y={0} stroke="#ff7a7a" strokeDasharray="4 4" strokeOpacity={0.6} />}
            <Tooltip
              cursor={{ stroke: "rgb(0 186 242 / 0.4)", strokeDasharray: "3 3" }}
              content={({ active, payload }) =>
                active && payload?.length ? (
                  <div className="glass rounded-lg px-3 py-2 text-[11px]">
                    <p className="text-fg-faint">{payload[0].payload.month}</p>
                    <p className="num mt-1 text-fg">
                      {t("projected")}: {formatMoney(payload[0].payload.balance, base, locale)}
                    </p>
                    <p className="num text-fg-muted">−{formatMoney(payload[0].payload.outflow, base, locale)}</p>
                  </div>
                ) : null
              }
            />
            <Area type="monotone" dataKey="balance" stroke="#5fd3ff" strokeWidth={1.6} fill="url(#balanceFill)" animationDuration={900} />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </Section>
  );
}

function CorridorPanel({ overview, profile }: { overview: Overview; profile: Profile }) {
  const t = useTranslations("app");
  const tCountry = useTranslations("countries");
  const locale = useLocale();
  const corridor = corridorByCurrency(overview.base_currency);
  const flow = overview.flows.find((f) => f.currency === overview.base_currency);
  const out = Number(flow?.outbound_inr_12m ?? 0);
  const inbound = Number(flow?.inbound_inr_12m ?? 0);

  useEffect(() => {
    if (corridor) globeActions.focusCity(corridor.hub.id);
  }, [corridor]);

  const flows = corridor
    ? [
        {
          cityId: corridor.hub.id,
          intensity: 0.9,
          direction: (out && inbound ? "both" : inbound > out ? "in" : "out") as "both" | "in" | "out",
        },
      ]
    : [];
  const country = profile.residence_country ? tCountry(profile.residence_country) : "";

  return (
    <Section title={t("corridorTitle")} body={t("corridorBody", { city: profile.residence_city ?? corridor?.hub.name ?? "" })}>
      <div className="relative -mx-5 -mt-4 aspect-[5/4] md:-mx-10">
        <FinancialGlobe flows={flows} labels={false} interactive className="absolute inset-0" />
        <div className="pointer-events-none absolute inset-x-5 bottom-2 flex justify-between gap-4 md:inset-x-10">
          <Flow label={t("outbound", { country })} value={out} />
          <Flow label={t("inbound", { country })} value={inbound} align="right" />
        </div>
      </div>
      {corridor && (
        <p className="num mt-4 font-mono text-[12px] text-fg-faint">
          1 {corridor.currency} = ₹{Number(overview.rates[corridor.currency]).toFixed(2)} ·{" "}
          {locale === "hi" ? corridor.hub.nameHi : corridor.hub.name}
        </p>
      )}
    </Section>
  );
}

function Flow({ label, value, align }: { label: string; value: number; align?: "right" }) {
  return (
    <div className={cn("glass rounded-xl px-3.5 py-2.5", align === "right" && "text-right")}>
      <p className="text-[11px] text-fg-faint">{label}</p>
      <p className="num mt-0.5 font-serif text-xl">
        <NumberTicker value={value} format={formatInrCompact} />
      </p>
    </div>
  );
}

function useRules() {
  return useApi<{ rules: RuleOut[] }>("/rules", { auth: false });
}

function RuleLink({ rule }: { rule?: RuleOut }) {
  const t = useTranslations("app");
  if (!rule) return null;
  return (
    <a href={rule.source_url} target="_blank" rel="noreferrer" className="num font-mono text-[11px] text-fg-faint underline decoration-line underline-offset-4 hover:text-fg">
      {rule.id} · {t("viewRule")} ↗
    </a>
  );
}

function StudentPanel({ overview, profile }: { overview: Overview; profile: Profile }) {
  const t = useTranslations("app.student");
  const locale = useLocale();
  const { data } = useRules();
  const tuition = overview.calendar.flatMap((m) => m.items).find((i) => i.category === "tuition");
  const workRule = data?.rules.find((r) => r.category === "student_work" && r.jurisdiction === profile.residence_country);
  const lrsRule = data?.rules.find((r) => r.id === overview.lrs.rule_id);
  const used = Number(overview.lrs.used_usd);
  const limit = Number(overview.lrs.limit_usd);

  return (
    <section className="grid gap-px bg-line sm:grid-cols-2">
      <div className="bg-ink-950 px-5 py-7 md:px-10">
        <p className="text-[12px] text-fg-faint">{t("termTitle")}</p>
        {tuition ? (
          <>
            <p className="num mt-2 font-serif text-[1.9rem] leading-none">{formatMoney(tuition.amount, tuition.currency, locale)}</p>
            <p className="num mt-1.5 text-[12px] text-fg-muted">
              {formatMoney(tuition.amount_inr, "INR", locale)} · {tuition.due_date}
            </p>
          </>
        ) : (
          <p className="mt-2 text-[14px] text-fg-faint">{t("termNone")}</p>
        )}
      </div>
      <div className="bg-ink-950 px-5 py-7 md:px-10">
        <p className="text-[12px] text-fg-faint">{t("lrsTitle")}</p>
        <p className="num mt-2 font-serif text-[1.9rem] leading-none">${Number(overview.lrs.headroom_usd).toLocaleString("en-US")}</p>
        <div className="mt-3 h-1 overflow-hidden rounded-full bg-line">
          <motion.div className="h-full bg-blue" initial={{ width: 0 }} animate={{ width: `${Math.min(100, (used / limit) * 100)}%` }} transition={{ duration: 1 }} />
        </div>
        <p className="mt-2 text-[11px] text-fg-faint">
          {t("lrsBody", { used: `$${used.toLocaleString("en-US")}`, limit: `$${limit.toLocaleString("en-US")}`, rule: lrsRule?.id ?? "" })}
        </p>
      </div>
      {workRule && (
        <div className="bg-ink-950 px-5 py-7 sm:col-span-2 md:px-10">
          <p className="text-[12px] text-fg-faint">{t("workTitle")}</p>
          <p className="mt-2 text-[15px] leading-relaxed text-fg/90">{workRule.title}</p>
          <p className="mt-1 text-[13px] leading-relaxed text-fg-muted">{workRule.summary}</p>
          <div className="mt-3">
            <RuleLink rule={workRule} />
          </div>
        </div>
      )}
    </section>
  );
}

function NriPanel({ overview, profile }: { overview: Overview; profile: Profile }) {
  const t = useTranslations("app.nri");
  const { data } = useRules();
  const residency = data?.rules.find((r) => r.id === "IN-TAX-RESIDENCY");
  const nreRule = data?.rules.find((r) => r.id === "IN-NRE-NRO-TAX");
  const days = profile.india_days_this_fy;
  const family = overview.calendar.flatMap((m) => m.items).filter((i) => i.category === "family_support");
  const familyTotal = family.reduce((s, i) => s + Number(i.amount_inr), 0);
  const thresholds = [
    { d: 120, label: "120" },
    { d: 182, label: "182" },
  ];

  return (
    <section className="grid gap-px bg-line">
      <div className="bg-ink-950 px-5 py-7 md:px-10">
        <div className="flex items-baseline justify-between">
          <p className="text-[12px] text-fg-faint">{t("residencyTitle")}</p>
          <RuleLink rule={residency} />
        </div>
        {days == null ? (
          <p className="mt-2 text-[14px] text-fg-faint">{t("residencyUnknown")}</p>
        ) : (
          <>
            <p className="num mt-2 font-serif text-[2.2rem] leading-none">
              {days}
              <span className="text-[1rem] text-fg-faint"> / 365</span>
            </p>
            <div className="relative mt-5 h-1.5 rounded-full bg-line">
              <motion.div
                className={cn("h-full rounded-full", days >= 182 ? "bg-negative" : days >= 120 ? "bg-warning" : "bg-blue")}
                initial={{ width: 0 }}
                animate={{ width: `${Math.min(100, (days / 365) * 100)}%` }}
                transition={{ duration: 1 }}
              />
              {thresholds.map((th) => (
                <span key={th.d} className="absolute -top-1 h-3.5 w-px bg-fg-muted" style={{ left: `${(th.d / 365) * 100}%` }}>
                  <span className="num absolute top-4 -translate-x-1/2 font-mono text-[10px] text-fg-faint">{th.label}</span>
                </span>
              ))}
            </div>
            <p className="mt-7 text-[12px] leading-relaxed text-fg-faint">{residency?.summary}</p>
          </>
        )}
      </div>
      <div className="grid gap-px bg-line sm:grid-cols-2">
        <div className="bg-ink-950 px-5 py-7 md:px-10">
          <p className="text-[12px] text-fg-faint">{t("familyTitle")}</p>
          <p className="num mt-2 font-serif text-[1.9rem] leading-none">{formatInrCompact(familyTotal)}</p>
          <p className="mt-1.5 text-[12px] text-fg-muted">12m · {family.length}×</p>
        </div>
        <div className="bg-ink-950 px-5 py-7 md:px-10">
          <div className="flex items-baseline justify-between">
            <p className="text-[12px] text-fg-faint">{t("accountsTitle")}</p>
            <RuleLink rule={nreRule} />
          </div>
          <ul className="mt-3 space-y-2 text-[12.5px] leading-relaxed text-fg-muted">
            <li className={cn(profile.has_nre && "text-fg")}>{t("nre")}</li>
            <li className={cn(profile.has_nro && "text-fg")}>{t("nro")}</li>
          </ul>
        </div>
      </div>
    </section>
  );
}

function Exposure({ overview }: { overview: Overview }) {
  const t = useTranslations("app");
  const locale = useLocale();
  if (!overview.exposure.length) return null;
  return (
    <Section title={t("exposureTitle")} body={t("exposureBody")} aside={<Link href="/app/forex" className={buttonClass("quiet", "sm")}>Forex →</Link>}>
      <ul className="divide-y divide-line border-y border-line">
        {overview.exposure.map((e) => (
          <li key={e.currency} className="grid grid-cols-[56px_1fr_auto] items-center gap-4 py-3.5 text-[14px]">
            <span className="num font-mono text-[12px] text-blue">{e.currency}</span>
            <span className="num text-fg-muted">{formatMoney(e.amount_foreign_12m, e.currency, locale)}</span>
            <span className="text-right">
              <span className="num block">{formatInrCompact(e.amount_inr_12m)}</span>
              <span className="num block text-[11px] text-fg-faint">
                {t("per1")} ≈ {formatInrCompact(Number(e.amount_inr_12m) / 100)}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </Section>
  );
}
