"use client";

import { useLocale, useTranslations } from "next-intl";
import { useEffect, useMemo, useState } from "react";
import { Area, AreaChart, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { NumberTicker } from "@/components/ui/NumberTicker";
import { SimulatedBadge } from "@/components/ui/SimulatedBadge";
import { useApi } from "@/hooks/use-api";
import { api } from "@/lib/api/client";
import type { ScenarioResponse } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { CORRIDORS } from "@/lib/corridors";
import { formatInrCompact, formatMoney, formatPct } from "@/lib/format";
import { PageHeader } from "./AppShell";
import { useWorkspace } from "./workspace";

type RateSeries = { currency: string; points: { date: string; rate: string }[]; change_pct: string; simulated: boolean };

const AXIS = { fill: "#5d6987", fontSize: 10 };

export function ForexPage() {
  const t = useTranslations("fxPage");
  const tc = useTranslations("common");
  const { overview } = useWorkspace();
  const base = overview?.base_currency && overview.base_currency !== "INR" ? overview.base_currency : "GBP";
  const [picked, setCurrency] = useState<string | null>(null);
  const currency = picked ?? base;

  return (
    <div>
      <PageHeader kicker={t("kicker")} title={t("title")} body={t("body")} actions={<SimulatedBadge label={tc("simulatedRate")} />} />
      <div className="flex gap-1.5 overflow-x-auto border-b border-line px-5 py-4 md:px-10" role="tablist">
        {CORRIDORS.map((c) => (
          <button
            key={c.currency}
            role="tab"
            aria-selected={currency === c.currency}
            onClick={() => setCurrency(c.currency)}
            className={cn(
              "num shrink-0 rounded-full border px-3.5 py-1.5 font-mono text-[12px] transition-colors",
              currency === c.currency ? "border-blue bg-blue/15 text-fg" : "border-line text-fg-faint hover:text-fg-muted",
            )}
          >
            INR/{c.currency}
          </button>
        ))}
      </div>
      <div className="grid gap-px bg-line xl:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <RateHistory currency={currency} />
        <ExposureTable />
      </div>
      <Scenario currency={currency} />
    </div>
  );
}

function RateHistory({ currency }: { currency: string }) {
  const t = useTranslations("fxPage");
  const [days, setDays] = useState<90 | 365 | 730>(90);
  const { data } = useApi<RateSeries>(`/fx/rates/${currency}?days=${days}`, { auth: false });
  const points = useMemo(() => data?.points.map((p) => ({ date: p.date, rate: Number(p.rate) })) ?? [], [data]);
  const rates = points.map((p) => p.rate);
  const high = rates.length ? Math.max(...rates) : 0;
  const low = rates.length ? Math.min(...rates) : 0;
  const last = rates.at(-1) ?? 0;

  return (
    <section className="bg-ink-950 px-5 py-8 md:px-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="font-serif text-[1.6rem]">{t("history")}</h2>
          <p className="num mt-2 font-serif text-[2.6rem] leading-none">
            ₹<NumberTicker value={last} format={(n) => n.toFixed(2)} />
          </p>
        </div>
        <div className="flex gap-1 rounded-full border border-line p-0.5 text-[12px]">
          {([90, 365, 730] as const).map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className={cn("rounded-full px-3 py-1 transition-colors", days === d ? "bg-white/10 text-fg" : "text-fg-faint hover:text-fg-muted")}
            >
              {t(`range.${d}`)}
            </button>
          ))}
        </div>
      </div>
      <dl className="mt-5 grid grid-cols-3 border-y border-line text-[12px]">
        {[
          [t("high"), `₹${high.toFixed(2)}`],
          [t("low"), `₹${low.toFixed(2)}`],
          [t("change"), data ? formatPct(data.change_pct) : "—"],
        ].map(([k, v]) => (
          <div key={k} className="py-3">
            <dt className="text-fg-faint">{k}</dt>
            <dd className="num mt-1 text-[15px] text-fg">{v}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-6 h-64">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={points} margin={{ top: 4, right: 0, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="rateFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#00baf2" stopOpacity={0.28} />
                <stop offset="100%" stopColor="#00baf2" stopOpacity={0} />
              </linearGradient>
            </defs>
            <XAxis dataKey="date" tickLine={false} axisLine={{ stroke: "rgb(148 170 220 / 0.15)" }} tick={AXIS} minTickGap={48} tickFormatter={(d: string) => d.slice(5)} />
            <YAxis orientation="right" tickLine={false} axisLine={false} width={48} tick={AXIS} domain={["dataMin - 0.5", "dataMax + 0.5"]} tickFormatter={(v: number) => v.toFixed(1)} />
            <Tooltip
              cursor={{ stroke: "rgb(0 186 242 / 0.4)", strokeDasharray: "3 3" }}
              content={({ active, payload }) =>
                active && payload?.length ? (
                  <div className="glass rounded-lg px-3 py-2 text-[11px]">
                    <p className="text-fg-faint">{payload[0].payload.date}</p>
                    <p className="num mt-0.5 text-fg">₹{Number(payload[0].payload.rate).toFixed(4)}</p>
                  </div>
                ) : null
              }
            />
            <Area type="monotone" dataKey="rate" stroke="#5fd3ff" strokeWidth={1.5} fill="url(#rateFill)" isAnimationActive={false} />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}

function ExposureTable() {
  const t = useTranslations("fxPage");
  const locale = useLocale();
  const { overview } = useWorkspace();
  const rows = overview?.exposure ?? [];
  return (
    <section className="bg-ink-950 px-5 py-8 md:px-10">
      <h2 className="font-serif text-[1.6rem]">{t("exposure")}</h2>
      <p className="mt-1.5 text-[13px] text-fg-faint">{t("exposureBody")}</p>
      {rows.length === 0 ? (
        <p className="mt-8 text-[14px] text-fg-faint">{t("noExposure")}</p>
      ) : (
        <table className="mt-6 w-full text-[13px]">
          <thead>
            <tr className="border-b border-line text-left text-[11px] text-fg-faint">
              <th className="py-2 font-normal">12m</th>
              <th className="py-2 text-right font-normal">INR</th>
              <th className="py-2 text-right font-normal text-negative/80">{t("plus5")}</th>
              <th className="py-2 text-right font-normal text-positive/80">{t("minus5")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rows.map((r) => {
              const inr = Number(r.amount_inr_12m);
              return (
                <tr key={r.currency}>
                  <td className="py-3.5">
                    <span className="num font-mono text-[11px] text-blue">{r.currency}</span>
                    <span className="num ml-3 text-fg-muted">{formatMoney(r.amount_foreign_12m, r.currency, locale)}</span>
                  </td>
                  <td className="num py-3.5 text-right">{formatInrCompact(inr)}</td>
                  <td className="num py-3.5 text-right text-negative">+{formatInrCompact(inr * 0.05)}</td>
                  <td className="num py-3.5 text-right text-positive">−{formatInrCompact(inr * 0.05)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}

function Scenario({ currency }: { currency: string }) {
  const t = useTranslations("fxPage");
  const tf = useTranslations("forex");
  const locale = useLocale();
  const { overview } = useWorkspace();
  const candidates = useMemo(() => {
    const seen = new Set<string>();
    return (overview?.calendar.flatMap((m) => m.items) ?? []).filter((i) => {
      if (i.currency !== currency || seen.has(i.obligation_id)) return false;
      seen.add(i.obligation_id);
      return true;
    }).sort((a, b) => Number(b.amount) - Number(a.amount));
  }, [overview, currency]);
  // Until the user picks something, default to the largest obligation in this currency.
  const [picked, setChoice] = useState<{ currency: string; id: string } | null>(null);
  const [customAmount, setCustomAmount] = useState<{ currency: string; value: number } | null>(null);
  const choice = picked?.currency === currency ? picked.id : (candidates[0]?.obligation_id ?? "custom");
  const chosen = candidates.find((c) => c.obligation_id === choice);
  const amount = customAmount?.currency === currency ? customAmount.value : chosen ? Number(chosen.amount) : 10000;
  const setAmount = (value: number) => setCustomAmount({ currency, value });
  const [shock, setShock] = useState(3);
  const [horizon, setHorizon] = useState(90);
  const [data, setData] = useState<ScenarioResponse | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const id = setTimeout(() => {
      api<ScenarioResponse>("/fx/scenarios", {
        method: "POST",
        auth: false,
        body: { currency, amount_foreign: amount || 1, horizon_days: horizon, shock_pct: shock },
        signal: controller.signal,
      })
        .then(setData)
        .catch(() => undefined);
    }, 200);
    return () => {
      clearTimeout(id);
      controller.abort();
    };
  }, [currency, amount, shock, horizon]);

  const chart = data?.bands.map((b) => ({
    day: b.day,
    outer: [Number(b.p5) * amount, Number(b.p95) * amount],
    inner: [Number(b.p25) * amount, Number(b.p75) * amount],
    median: Number(b.p50) * amount,
  }));
  const base = data ? Number(data.base_inr) : 0;
  const shocked = data?.shock ? Number(data.shock.shocked_inr) : base;

  return (
    <section className="border-t border-line px-5 py-10 md:px-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="font-serif text-[1.9rem]">{t("scenario")}</h2>
          <p className="mt-1.5 max-w-[36rem] text-[13px] text-fg-faint">{t("scenarioBody")}</p>
        </div>
      </div>
      <div className="mt-8 grid gap-10 xl:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
        <div className="space-y-7">
          <label className="block">
            <span className="text-[12px] text-fg-faint">{t("obligation")}</span>
            <select
              value={choice}
              onChange={(e) => {
                setChoice({ currency, id: e.target.value });
                setCustomAmount(null);
              }}
              className="mt-1.5 w-full border-b border-line-strong bg-transparent py-2.5 text-[15px] focus:border-blue focus:outline-none [&>option]:bg-ink-900"
            >
              {candidates.map((c) => (
                <option key={c.obligation_id} value={c.obligation_id}>
                  {c.label} · {formatMoney(c.amount, c.currency, locale)}
                </option>
              ))}
              <option value="custom">{t("custom")}</option>
            </select>
          </label>
          <Range
            label={tf("amount")}
            value={amount}
            min={100}
            max={Math.max(50000, amount)}
            step={50}
            onChange={(v) => {
              setAmount(v);
              setChoice({ currency, id: "custom" });
            }}
            display={formatMoney(amount, currency, locale)}
          />
          <Range label={tf("shock")} value={shock} min={-10} max={10} step={0.5} onChange={setShock} display={`${currency} ${shock > 0 ? "+" : ""}${shock.toFixed(1)}%`} />
          <Range label={t("horizon")} value={horizon} min={7} max={180} step={1} onChange={setHorizon} display={t("days", { n: horizon })} />
          <dl className="grid grid-cols-3 divide-x divide-line border-y border-line">
            {[
              [tf("today"), base],
              [tf("shocked"), shocked],
              [tf("difference"), shocked - base],
            ].map(([k, v], i) => (
              <div key={k as string} className="px-3 py-4 first:pl-0">
                <dt className="text-[11px] text-fg-faint">{k}</dt>
                <dd className={cn("num mt-1.5 font-serif text-[1.5rem] leading-none", i === 2 && (v as number) > 0 && "text-negative", i === 2 && (v as number) < 0 && "text-positive")}>
                  {data ? <NumberTicker value={v as number} format={(n) => (i === 2 && n > 0 ? "+" : "") + formatInrCompact(n)} /> : "—"}
                </dd>
              </div>
            ))}
          </dl>
          {data && (
            <div>
              <p className="text-[13px] text-fg">{t("replayTitle")}</p>
              <p className="mt-1 text-[12px] text-fg-faint">{t("replayBody", { window: data.replay.window_days, horizon: data.replay.horizon_days })}</p>
              <div className="mt-3 grid grid-cols-3 gap-px overflow-hidden rounded-xl border border-line bg-line text-center">
                {[
                  [t("worst"), data.replay.worst_pct, "text-negative"],
                  [t("median"), data.replay.median_pct, "text-fg"],
                  [t("best"), data.replay.best_pct, "text-positive"],
                ].map(([k, v, c]) => (
                  <div key={k} className="bg-ink-950 py-3">
                    <p className="text-[11px] text-fg-faint">{k}</p>
                    <p className={cn("num mt-1 text-[15px]", c)}>{formatPct(v)}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
        <div>
          <p className="text-[12px] text-fg-faint">{tf("band")}</p>
          <div className="mt-3 h-[340px]">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chart ?? []} margin={{ top: 8, right: 0, left: 0, bottom: 0 }}>
                <XAxis dataKey="day" tickLine={false} axisLine={{ stroke: "rgb(148 170 220 / 0.15)" }} tick={AXIS} tickFormatter={(d) => `D${d}`} minTickGap={40} />
                <YAxis orientation="right" tickLine={false} axisLine={false} width={60} tick={AXIS} domain={["auto", "auto"]} tickFormatter={(v: number) => formatInrCompact(v)} />
                <Tooltip
                  cursor={{ stroke: "rgb(0 186 242 / 0.4)", strokeDasharray: "3 3" }}
                  content={({ active, payload }) =>
                    active && payload?.length ? (
                      <div className="glass rounded-lg px-3 py-2 text-[11px]">
                        <p className="text-fg-faint">Day {payload[0].payload.day}</p>
                        <p className="num mt-0.5 text-fg">{formatInrCompact(payload[0].payload.median)}</p>
                        <p className="num text-fg-muted">
                          {formatInrCompact(payload[0].payload.outer[0])} – {formatInrCompact(payload[0].payload.outer[1])}
                        </p>
                      </div>
                    ) : null
                  }
                />
                <Area dataKey="outer" stroke="none" fill="#00baf2" fillOpacity={0.09} isAnimationActive={false} />
                <Area dataKey="inner" stroke="none" fill="#00baf2" fillOpacity={0.18} isAnimationActive={false} />
                <Line dataKey="median" stroke="#5fd3ff" strokeWidth={1.5} dot={false} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-3 text-[11px] text-fg-faint">{tf("disclaimer")}</p>
        </div>
      </div>
    </section>
  );
}

function Range(props: { label: string; value: number; min: number; max: number; step: number; onChange: (v: number) => void; display: string }) {
  const pct = ((props.value - props.min) / (props.max - props.min)) * 100;
  return (
    <label className="block">
      <span className="flex items-baseline justify-between text-[12px] text-fg-faint">
        {props.label}
        <span className="num font-mono text-[13px] text-fg">{props.display}</span>
      </span>
      <input
        type="range"
        min={props.min}
        max={props.max}
        step={props.step}
        value={props.value}
        onChange={(e) => props.onChange(Number(e.target.value))}
        className="vs-range mt-3 w-full"
        style={{ "--pct": `${pct}%` } as React.CSSProperties}
      />
    </label>
  );
}
