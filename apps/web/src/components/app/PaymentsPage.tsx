"use client";

import { AnimatePresence, motion } from "motion/react";
import { useSearchParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { HoldToConfirm } from "@/components/ui/HoldToConfirm";
import { SimulatedBadge } from "@/components/ui/SimulatedBadge";
import { useApi } from "@/hooks/use-api";
import { api } from "@/lib/api/client";
import type { ComplianceItem, PaymentIntent, PaymentStatus, Quote } from "@/lib/api/models";
import type { RuleOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatInrCompact, formatMoney } from "@/lib/format";
import { PageHeader } from "./AppShell";
import { useWorkspace } from "./workspace";

type Step = "details" | "quote" | "compliance" | "consent" | "status";
const STEPS: Step[] = ["details", "quote", "compliance", "consent", "status"];
const PURPOSES = ["education", "education_loan", "family_maintenance", "medical", "gift", "investment", "other"] as const;
const TIMELINE: PaymentStatus[] = ["compliance_checked", "consented", "simulated_submitted", "simulated_processing", "simulated_settled"];

export function PaymentsPage() {
  const t = useTranslations("payments");
  const tc = useTranslations("common");
  const params = useSearchParams();
  const { data: intents, reload } = useApi<PaymentIntent[]>("/payments/intents");
  const [active, setActive] = useState<string | "new" | null>(params.get("obligation") ? "new" : null);

  return (
    <div>
      <PageHeader
        kicker={t("kicker")}
        title={t("title")}
        body={t("body")}
        actions={
          <Button onClick={() => setActive("new")} size="md">
            + {t("new")}
          </Button>
        }
      />
      <div className="flex items-start gap-3 border-b border-warning/20 bg-warning/[0.05] px-5 py-3 text-[12.5px] text-warning/90 md:px-10">
        <span className="mt-1 size-1.5 shrink-0 rounded-full bg-warning" />
        {t("banner")}
      </div>
      <div className="grid gap-px bg-line xl:grid-cols-[340px_minmax(0,1fr)]">
        <aside className="bg-ink-950 px-5 py-8 md:px-8">
          <h2 className="text-[12px] uppercase tracking-[0.16em] text-fg-faint">{t("history")}</h2>
          {!intents?.length ? (
            <p className="mt-6 text-[14px] text-fg-faint">{t("empty")}</p>
          ) : (
            <ul className="mt-4 divide-y divide-line">
              {intents.map((i) => (
                <li key={i.id}>
                  <button
                    onClick={() => setActive(i.id)}
                    className={cn("flex w-full items-center justify-between gap-3 py-3.5 text-left transition-colors", active === i.id ? "text-fg" : "text-fg-muted hover:text-fg")}
                  >
                    <span className="min-w-0">
                      <span className="num block text-[14px]">{formatMoney(i.amount_foreign, i.currency)}</span>
                      <span className="block truncate text-[11px] text-fg-faint">
                        {t(`purposes.${i.purpose}` as never)} · {new Date(i.created_at).toLocaleDateString()}
                      </span>
                    </span>
                    <StatusPill status={i.status} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>
        <section className="min-h-[60vh] bg-ink-950">
          <AnimatePresence mode="wait">
            {active === "new" ? (
              <motion.div key="new" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
                <PrepareFlow
                  initialObligation={params.get("obligation")}
                  onCreated={(id) => {
                    void reload();
                    setActive(id);
                  }}
                />
              </motion.div>
            ) : active ? (
              <motion.div key={active} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
                <IntentView id={active} onChange={() => void reload()} />
              </motion.div>
            ) : (
              <div className="flex h-full min-h-[50vh] items-center justify-center px-6 text-center text-[14px] text-fg-faint">
                <SimulatedBadge label={tc("simulated")} className="mr-3" /> {t("body")}
              </div>
            )}
          </AnimatePresence>
        </section>
      </div>
    </div>
  );
}

function StatusPill({ status }: { status: PaymentStatus }) {
  const t = useTranslations("payments.states");
  return (
    <span
      className={cn(
        "shrink-0 rounded-full px-2 py-0.5 text-[10px] font-medium",
        status === "simulated_settled" && "bg-positive/15 text-positive",
        status === "cancelled" && "bg-white/5 text-fg-faint",
        status.startsWith("simulated_") && status !== "simulated_settled" && "bg-blue/15 text-blue",
        ["draft", "quoted", "compliance_checked", "consented"].includes(status) && "bg-warning/10 text-warning",
      )}
    >
      {t(status)}
    </span>
  );
}

function Stepper({ step }: { step: Step }) {
  const t = useTranslations("payments.steps");
  const idx = STEPS.indexOf(step);
  return (
    <ol className="flex gap-2 border-b border-line px-5 py-4 text-[12px] md:px-10">
      {STEPS.map((s, i) => (
        <li key={s} className={cn("flex items-center gap-2", i <= idx ? "text-fg" : "text-fg-faint")}>
          <span className={cn("num flex size-5 items-center justify-center rounded-full border font-mono text-[10px]", i < idx ? "border-blue bg-blue text-ink-950" : i === idx ? "border-blue text-blue" : "border-line")}>
            {i + 1}
          </span>
          <span className="hidden sm:inline">{t(s)}</span>
          {i < STEPS.length - 1 && <span className="mx-1 hidden h-px w-6 bg-line sm:block" />}
        </li>
      ))}
    </ol>
  );
}

function PrepareFlow({ initialObligation, onCreated }: { initialObligation: string | null; onCreated: (id: string) => void }) {
  const t = useTranslations("payments");
  const locale = useLocale();
  const { me, overview } = useWorkspace();
  const crossBorder = useMemo(
    () => (me?.obligations ?? []).filter((o) => o.direction === "india_to_abroad" || o.direction === "abroad_to_india"),
    [me],
  );
  const base = overview?.base_currency ?? "GBP";
  // Picking an obligation pre-fills currency, amount, direction and purpose from it.
  const prefill = (id: string) => {
    const ob = crossBorder.find((o) => o.id === id);
    const rate = Number(overview?.rates[base] ?? 1);
    return {
      currency: !ob || ob.currency === "INR" ? base : ob.currency,
      // INR-denominated items (e.g. family support) are converted at the simulated rate for the foreign leg.
      amount: !ob ? 0 : ob.currency === "INR" ? Math.round(Number(ob.amount) / rate) : Number(ob.amount),
      direction: ((ob?.direction as "india_to_abroad" | "abroad_to_india" | undefined) ?? "india_to_abroad"),
      purpose: defaultPurpose(ob?.category, me?.profile.funding_sources),
    };
  };
  const [obligationId, setObligationId] = useState<string>(initialObligation ?? crossBorder[0]?.id ?? "");
  const [initial] = useState(() => prefill(obligationId));
  const [currency, setCurrency] = useState(initial.currency);
  const [amount, setAmount] = useState(initial.amount);
  const [direction, setDirection] = useState<"india_to_abroad" | "abroad_to_india">(initial.direction);
  const [purpose, setPurpose] = useState<string>(initial.purpose);
  const [quote, setQuote] = useState<Quote | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const chooseObligation = (id: string) => {
    const next = prefill(id);
    setObligationId(id);
    setCurrency(next.currency);
    setAmount(next.amount);
    setDirection(next.direction);
    setPurpose(next.purpose);
    setQuote(null);
  };

  const body = { obligation_id: obligationId || undefined, currency, amount_foreign: amount, direction, purpose };

  async function getQuote() {
    setBusy(true);
    setError(null);
    try {
      setQuote(await api<Quote>("/payments/quote", { method: "POST", body }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function createIntent() {
    setBusy(true);
    setError(null);
    try {
      const intent = await api<PaymentIntent>("/payments/intents", { method: "POST", body });
      onCreated(intent.id);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  const fieldCls = "mt-1.5 w-full border-b border-line-strong bg-transparent py-2.5 text-[15px] focus:border-blue focus:outline-none [&>option]:bg-ink-900";

  return (
    <div>
      <Stepper step={quote ? "quote" : "details"} />
      <div className="grid gap-10 px-5 py-8 md:px-10 2xl:grid-cols-2">
        <div className="space-y-7">
          <label className="block">
            <span className="text-[12px] text-fg-faint">{t("obligation")}</span>
            <select className={fieldCls} value={obligationId} onChange={(e) => chooseObligation(e.target.value)}>
              {crossBorder.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.label} · {formatMoney(o.amount, o.currency, locale)} · {o.next_due_date}
                </option>
              ))}
              <option value="">{t("none")}</option>
            </select>
          </label>
          <div className="grid grid-cols-[110px_1fr] gap-4">
            <label className="block">
              <span className="text-[12px] text-fg-faint">{t("amount")}</span>
              <select className={cn(fieldCls, "num font-mono")} value={currency} onChange={(e) => { setCurrency(e.target.value); setQuote(null); }}>
                {["GBP", "USD", "CAD", "AUD", "EUR", "AED"].map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="text-[12px] text-transparent">.</span>
              <input
                type="number"
                min={1}
                className={cn(fieldCls, "num")}
                value={amount || ""}
                onChange={(e) => {
                  setAmount(Number(e.target.value));
                  setQuote(null);
                }}
              />
            </label>
          </div>
          <div className="grid gap-6 sm:grid-cols-2">
            <label className="block">
              <span className="text-[12px] text-fg-faint">{t("direction")}</span>
              <select className={fieldCls} value={direction} onChange={(e) => { setDirection(e.target.value as typeof direction); setQuote(null); }}>
                <option value="india_to_abroad">India → {currency}</option>
                <option value="abroad_to_india">{currency} → India</option>
              </select>
            </label>
            <label className="block">
              <span className="text-[12px] text-fg-faint">{t("purpose")}</span>
              <select className={fieldCls} value={purpose} onChange={(e) => { setPurpose(e.target.value); setQuote(null); }}>
                {PURPOSES.map((p) => (
                  <option key={p} value={p}>
                    {t(`purposes.${p}`)}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {error && <p className="text-[13px] text-negative">{error}</p>}
          <div className="flex gap-3">
            <Button variant={quote ? "outline" : "primary"} onClick={getQuote} disabled={busy || amount <= 0}>
              {t("getQuote")}
            </Button>
            {quote && (
              <Button onClick={createIntent} disabled={busy}>
                {t("checkCompliance")} →
              </Button>
            )}
          </div>
        </div>
        <AnimatePresence>{quote && <QuoteView quote={quote} />}</AnimatePresence>
      </div>
    </div>
  );
}

function defaultPurpose(category?: string, funding?: string[] | null) {
  if (category === "tuition") return funding?.includes("loan") ? "education_loan" : "education";
  if (category === "family_support") return "family_maintenance";
  if (category === "insurance") return "medical";
  return "other";
}

function QuoteView({ quote }: { quote: Quote }) {
  const t = useTranslations("payments");
  const tc = useTranslations("common");
  const { data: rules } = useApi<{ rules: RuleOut[] }>("/rules", { auth: false });
  const total = Number(quote.total_inr);
  const lines = quote.lines.filter((l) => Number(l.amount_inr) !== 0);
  // The conversion itself dwarfs every fee, so costs are scaled against each other to stay visible.
  const baseKey = lines[0]?.key;
  const max = Math.max(...lines.filter((l) => l.key !== baseKey).map((l) => Math.abs(Number(l.amount_inr))), 1);

  return (
    <motion.div initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.4 }}>
      <div className="flex items-center justify-between">
        <h3 className="font-serif text-[1.5rem]">{t("quoteTitle")}</h3>
        <SimulatedBadge label={tc("simulated")} />
      </div>
      <dl className="mt-4 grid grid-cols-3 border-y border-line text-[12px]">
        {[
          [t("mid"), quote.mid_rate],
          [t("applied"), quote.applied_rate],
          [t("effective"), quote.effective_rate],
        ].map(([k, v]) => (
          <div key={k} className="py-3">
            <dt className="text-fg-faint">{k}</dt>
            <dd className="num mt-1 text-[14px]">₹{Number(v).toFixed(4)}</dd>
          </div>
        ))}
      </dl>
      {/* Waterfall: each line's share of the total, so hidden costs are visible. */}
      <ul className="mt-5 space-y-3">
        {lines.map((l, i) => {
          const v = Number(l.amount_inr);
          const rule = rules?.rules.find((r) => r.id === l.rule_id);
          return (
            <li key={l.key} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1.5 text-[13px]">
              <span className="text-fg-muted">
                {l.label}
                {rule && (
                  <a href={rule.source_url} target="_blank" rel="noreferrer" className="num ml-2 font-mono text-[10px] text-fg-faint hover:text-blue">
                    {rule.id} ↗
                  </a>
                )}
              </span>
              <span className="num">{formatMoney(v, "INR", "en", 2)}</span>
              <span className="col-span-2 h-1 overflow-hidden rounded-full bg-line">
                <motion.span
                  className={cn("block h-full rounded-full", i === 0 ? "bg-blue" : "bg-warning")}
                  initial={{ width: 0 }}
                  animate={{ width: i === 0 ? "100%" : `${(Math.abs(v) / max) * 100}%` }}
                  transition={{ duration: 0.8, delay: i * 0.08 }}
                />
              </span>
            </li>
          );
        })}
      </ul>
      <div className="mt-6 flex items-end justify-between border-t border-line pt-4">
        <span className="text-[12px] text-fg-faint">{t("total")}</span>
        <span className="num font-serif text-[2.2rem] leading-none">{formatMoney(total, "INR", "en", 0)}</span>
      </div>
      {quote.warnings.length > 0 && (
        <ul className="mt-5 space-y-2">
          {quote.warnings.map((w) => (
            <li key={w} className="rounded-lg border border-warning/25 bg-warning/[0.06] px-3 py-2 text-[12.5px] text-warning/90">
              {w}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-4 text-[11px] text-fg-faint">{quote.disclaimer}</p>
    </motion.div>
  );
}

function IntentView({ id, onChange }: { id: string; onChange: () => void }) {
  const t = useTranslations("payments");
  const locale = useLocale();
  const [intent, setIntent] = useState<PaymentIntent | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchIntent = useCallback(() => api<PaymentIntent>(`/payments/intents/${id}`), [id]);

  useEffect(() => {
    let alive = true;
    fetchIntent()
      .then((i) => alive && setIntent(i))
      .catch((e: Error) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, [fetchIntent]);

  // While the simulated partner is "working", poll so the timeline advances live.
  const working = intent ? ["simulated_submitted", "simulated_processing"].includes(intent.status) : false;
  useEffect(() => {
    if (!working) return;
    const h = setInterval(() => {
      fetchIntent()
        .then((i) => {
          setIntent(i);
          onChange();
        })
        .catch(() => undefined);
    }, 4000);
    return () => clearInterval(h);
  }, [working, fetchIntent, onChange]);

  async function act(path: string, body?: unknown) {
    setError(null);
    try {
      setIntent(await api<PaymentIntent>(`/payments/intents/${id}/${path}`, { method: "POST", body }));
      onChange();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (!intent) return <p className="px-10 py-10 text-fg-faint">{error ?? "…"}</p>;
  const step: Step =
    intent.status === "compliance_checked" ? "compliance" : intent.status === "consented" ? "consent" : "status";
  const amountLabel = formatMoney(intent.amount_foreign, intent.currency, locale);
  const inrLabel = intent.quote ? formatInrCompact(intent.quote.total_inr) : "";

  return (
    <div>
      <Stepper step={step} />
      <div className="grid gap-10 px-5 py-8 md:px-10 2xl:grid-cols-2">
        <div className="space-y-8">
          <div>
            <p className="text-[12px] text-fg-faint">{t(`purposes.${intent.purpose}` as never)}</p>
            <p className="num mt-1 font-serif text-[2.6rem] leading-none">{amountLabel}</p>
            <p className="num mt-1.5 text-[13px] text-fg-muted">{inrLabel}</p>
          </div>
          {intent.compliance && <Checklist items={intent.compliance.items} blocking={intent.compliance.blocking} />}
          {error && <p className="text-[13px] text-negative">{error}</p>}
          {intent.status === "compliance_checked" && (
            <div className="space-y-4 rounded-2xl border border-line p-5">
              <h3 className="font-serif text-[1.4rem]">{t("consentTitle")}</h3>
              <p className="text-[13px] leading-relaxed text-fg-muted">{t("consentText", { amount: amountLabel, inr: inrLabel })}</p>
              <HoldToConfirm
                label={t("hold")}
                holdingLabel={t("holding")}
                disabled={intent.compliance?.blocking}
                onConfirm={() => act("consent", { accepted: true, text_version: "2026-12-v1" })}
              />
              <button onClick={() => act("cancel")} className="w-full text-center text-[12px] text-fg-faint hover:text-fg">
                {t("cancel")}
              </button>
            </div>
          )}
          {intent.status === "consented" && (
            <div className="flex gap-3">
              <Button size="lg" onClick={() => act("submit")}>
                {t("submit")} →
              </Button>
              <Button size="lg" variant="ghost" onClick={() => act("cancel")}>
                {t("cancel")}
              </Button>
            </div>
          )}
        </div>
        <div className="space-y-8">
          <Timeline intent={intent} />
          {intent.quote && <QuoteView quote={intent.quote} />}
        </div>
      </div>
    </div>
  );
}

function Checklist({ items, blocking }: { items: ComplianceItem[]; blocking: boolean }) {
  const t = useTranslations("payments");
  const { data: rules } = useApi<{ rules: RuleOut[] }>("/rules", { auth: false });
  return (
    <div>
      <h3 className="font-serif text-[1.4rem]">{t("complianceTitle")}</h3>
      <ul className="mt-4 divide-y divide-line border-y border-line">
        {items.map((item, i) => {
          const rule = rules?.rules.find((r) => r.id === item.rule_id);
          return (
            <motion.li
              key={item.id}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.08 }}
              className="grid grid-cols-[auto_1fr] gap-x-3 py-3.5"
            >
              <span
                className={cn(
                  "mt-1.5 size-2 rounded-full",
                  item.status === "ok" && "bg-positive",
                  item.status === "warning" && "bg-warning",
                  item.status === "action_required" && "bg-negative",
                )}
              />
              <div>
                <p className="flex flex-wrap items-baseline justify-between gap-2 text-[14px]">
                  {item.label}
                  <span
                    className={cn(
                      "text-[10px] uppercase tracking-[0.14em]",
                      item.status === "ok" && "text-positive",
                      item.status === "warning" && "text-warning",
                      item.status === "action_required" && "text-negative",
                    )}
                  >
                    {t(item.status)}
                  </span>
                </p>
                <p className="mt-1 text-[12.5px] leading-relaxed text-fg-muted">{item.detail}</p>
                {rule && (
                  <a href={rule.source_url} target="_blank" rel="noreferrer" className="num mt-1 inline-block font-mono text-[10px] text-fg-faint hover:text-blue">
                    {rule.id} · {rule.source_name} ↗
                  </a>
                )}
              </div>
            </motion.li>
          );
        })}
      </ul>
      {blocking && <p className="mt-3 text-[12.5px] text-negative">{t("blocking")}</p>}
    </div>
  );
}

function Timeline({ intent }: { intent: PaymentIntent }) {
  const t = useTranslations("payments");
  const reached = new Map((intent.events ?? []).map((e) => [e.status, e.created_at]));
  const currentIdx = TIMELINE.indexOf(intent.status);
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <h3 className="font-serif text-[1.4rem]">{t("statusTitle")}</h3>
        {intent.partner && (
          <span className="text-[11px] text-fg-faint">
            {t("partner")}: {intent.partner}
          </span>
        )}
      </div>
      {intent.status === "cancelled" ? (
        <p className="mt-4 text-[14px] text-fg-faint">{t("states.cancelled")}</p>
      ) : (
        <ol className="relative mt-5 space-y-5 border-l border-line pl-6">
          {TIMELINE.map((s, i) => {
            const done = i <= currentIdx;
            const at = reached.get(s);
            return (
              <li key={s} className="relative">
                <motion.span
                  className={cn("absolute -left-[29px] top-1 size-2.5 rounded-full border", done ? "border-blue bg-blue" : "border-line bg-ink-950")}
                  initial={false}
                  animate={done ? { scale: [1, 1.5, 1] } : { scale: 1 }}
                  transition={{ duration: 0.5 }}
                />
                <p className={cn("text-[14px]", done ? "text-fg" : "text-fg-faint")}>{t(`states.${s}`)}</p>
                {at && <p className="num text-[11px] text-fg-faint">{new Date(at).toLocaleString()}</p>}
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
