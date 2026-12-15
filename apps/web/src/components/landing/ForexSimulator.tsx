"use client";

import { useLocale, useTranslations } from "next-intl";
import { useEffect, useMemo, useState } from "react";
import { Area, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { globeActions } from "@/components/globe/globe-store";
import { NumberTicker } from "@/components/ui/NumberTicker";
import { SimulatedBadge } from "@/components/ui/SimulatedBadge";
import { api } from "@/lib/api/client";
import type { ScenarioResponse } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { CORRIDORS } from "@/lib/corridors";
import { formatInrCompact, formatMoney } from "@/lib/format";
import { Kicker, Reveal } from "./Reveal";
import { useChapter } from "./use-chapter";

const PRESETS: Record<string, { amount: number; max: number; step: number }> = {
  GBP: { amount: 14250, max: 40000, step: 250 },
  USD: { amount: 25000, max: 60000, step: 500 },
  CAD: { amount: 18000, max: 50000, step: 500 },
  AUD: { amount: 22000, max: 50000, step: 500 },
  AED: { amount: 6000, max: 30000, step: 250 },
  EUR: { amount: 1500, max: 20000, step: 100 },
};

export function ForexSimulator() {
  const t = useTranslations("forex");
  const tc = useTranslations("common");
  const locale = useLocale();
  const [currency, setCurrency] = useState("GBP");
  const [amount, setAmount] = useState(PRESETS.GBP.amount);
  const [shock, setShock] = useState(-4);
  const [data, setData] = useState<ScenarioResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const corridor = CORRIDORS.find((c) => c.currency === currency)!;
  const ref = useChapter<HTMLElement>(() => globeActions.focusCity(corridor.hub.id));

  useEffect(() => {
    const controller = new AbortController();
    const id = setTimeout(async () => {
      try {
        const res = await api<ScenarioResponse>("/fx/scenarios", {
          method: "POST",
          auth: false,
          body: { currency, amount_foreign: amount, horizon_days: 90, shock_pct: shock },
          signal: controller.signal,
        });
        setData(res);
        setFailed(false);
      } catch (e) {
        if ((e as Error).name !== "AbortError") setFailed(true);
      }
    }, 220);
    return () => {
      clearTimeout(id);
      controller.abort();
    };
  }, [currency, amount, shock]);

  const chart = useMemo(
    () =>
      data?.bands.map((b) => ({
        day: b.day,
        outer: [Number(b.p5) * amount, Number(b.p95) * amount],
        inner: [Number(b.p25) * amount, Number(b.p75) * amount],
        median: Number(b.p50) * amount,
      })) ?? [],
    [data, amount],
  );

  const base = data ? Number(data.base_inr) : 0;
  const shocked = data?.shock ? Number(data.shock.shocked_inr) : base;
  const delta = shocked - base;

  return (
    <section id="forex" ref={ref} className="relative scroll-mt-20 py-[14vh]">
      <Reveal>
        <Kicker>{t("kicker")}</Kicker>
        <h2 className="max-w-[17ch] font-serif text-[clamp(2.2rem,4.6vw,4rem)] leading-[1.02]">{t("title")}</h2>
        <p className="mt-6 max-w-[34rem] text-[15px] leading-relaxed text-fg-muted">{t("body")}</p>
      </Reveal>

      <Reveal delay={0.1} className="mt-12 max-w-[40rem] rounded-2xl bg-ink-950/85 backdrop-blur-sm md:bg-transparent md:backdrop-blur-none">
        <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Currency">
          {CORRIDORS.map((c) => (
            <button
              key={c.currency}
              type="button"
              role="radio"
              aria-checked={currency === c.currency}
              onClick={() => {
                setCurrency(c.currency);
                setAmount(PRESETS[c.currency].amount);
                globeActions.focusCity(c.hub.id);
              }}
              className={cn(
                "num rounded-full border px-3 py-1.5 font-mono text-[12px] transition-colors",
                currency === c.currency ? "border-blue bg-blue/15 text-fg" : "border-line text-fg-faint hover:text-fg-muted",
              )}
            >
              {c.currency}
            </button>
          ))}
        </div>

        <div className="mt-8 grid gap-7 sm:grid-cols-2">
          <Slider
            label={t("amount")}
            value={amount}
            min={PRESETS[currency].step}
            max={PRESETS[currency].max}
            step={PRESETS[currency].step}
            onChange={setAmount}
            display={formatMoney(amount, currency, locale)}
          />
          <Slider
            label={t("shock")}
            value={shock}
            min={-10}
            max={10}
            step={0.5}
            onChange={setShock}
            display={`${currency} ${shock > 0 ? "+" : ""}${shock.toFixed(1)}%`}
          />
        </div>

        <dl className="mt-10 grid grid-cols-3 divide-x divide-line border-y border-line">
          <Stat label={t("today")} value={data ? <NumberTicker value={base} format={formatInrCompact} /> : "—"} />
          <Stat label={t("shocked")} value={data ? <NumberTicker value={shocked} format={formatInrCompact} /> : "—"} />
          <Stat
            label={t("difference")}
            value={
              data ? <NumberTicker value={delta} format={(n) => (n > 0 ? "+" : "") + formatInrCompact(n)} /> : "—"
            }
            tone={delta > 0 ? "neg" : delta < 0 ? "pos" : undefined}
          />
        </dl>

        <div className="mt-8 flex items-center justify-between">
          <p className="text-[12px] text-fg-faint">{t("band")}</p>
          <SimulatedBadge label={tc("simulated")} />
        </div>
        <div className="mt-3 h-56 w-full">
          {failed && !data ? (
            <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-line text-[13px] text-fg-faint">
              Simulation service is offline — no numbers shown rather than invented ones.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chart} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
                <defs>
                  <linearGradient id="fanOuter" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#00baf2" stopOpacity={0.16} />
                    <stop offset="100%" stopColor="#00baf2" stopOpacity={0.06} />
                  </linearGradient>
                </defs>
                <XAxis
                  dataKey="day"
                  tickLine={false}
                  axisLine={{ stroke: "rgb(148 170 220 / 0.15)" }}
                  tick={{ fill: "#5d6987", fontSize: 10 }}
                  tickFormatter={(d) => `D${d}`}
                  interval="preserveStartEnd"
                  minTickGap={40}
                />
                <YAxis
                  orientation="right"
                  tickLine={false}
                  axisLine={false}
                  width={56}
                  tick={{ fill: "#5d6987", fontSize: 10 }}
                  tickFormatter={(v: number) => formatInrCompact(v)}
                  domain={["auto", "auto"]}
                />
                <Tooltip content={<FanTooltip />} cursor={{ stroke: "rgb(0 186 242 / 0.4)", strokeDasharray: "3 3" }} />
                <Area dataKey="outer" stroke="none" fill="url(#fanOuter)" isAnimationActive={false} />
                <Area dataKey="inner" stroke="none" fill="#00baf2" fillOpacity={0.18} isAnimationActive={false} />
                <Line dataKey="median" stroke="#5fd3ff" strokeWidth={1.5} dot={false} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          )}
        </div>
        <p className="mt-4 text-[11px] leading-relaxed text-fg-faint">{t("disclaimer")}</p>
      </Reveal>
    </section>
  );
}

function Slider(props: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  display: string;
}) {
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

function Stat({ label, value, tone }: { label: string; value: React.ReactNode; tone?: "pos" | "neg" }) {
  return (
    <div className="px-3 py-4 first:pl-0 sm:px-5">
      <dt className="text-[11px] text-fg-faint">{label}</dt>
      <dd
        className={cn(
          "mt-1.5 font-serif text-[clamp(1.3rem,2.4vw,1.9rem)] leading-none",
          tone === "neg" && "text-negative",
          tone === "pos" && "text-positive",
        )}
      >
        {value}
      </dd>
    </div>
  );
}

type FanPayload = { payload: { day: number; outer: number[]; median: number } };

function FanTooltip({ active, payload }: { active?: boolean; payload?: FanPayload[] }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="glass rounded-lg px-3 py-2 text-[11px]">
      <p className="text-fg-faint">Day {p.day}</p>
      <p className="num mt-1 text-fg">Median {formatInrCompact(p.median)}</p>
      <p className="num text-fg-muted">
        {formatInrCompact(p.outer[0])} – {formatInrCompact(p.outer[1])}
      </p>
    </div>
  );
}
