"use client";

import { AnimatePresence, motion } from "motion/react";
import { useSearchParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useMemo, useState } from "react";
import { Wordmark } from "@/components/brand/Wordmark";
import { Button } from "@/components/ui/Button";
import { Field, SelectField } from "@/components/ui/Field";
import { NumberTicker } from "@/components/ui/NumberTicker";
import { SimulatedBadge } from "@/components/ui/SimulatedBadge";
import { useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import type {
  CountryCode,
  IncomeInput,
  MeResponse,
  ObligationInput,
  Overview,
  Profile,
  Segment,
} from "@/lib/api/models";
import { cn } from "@/lib/cn";
import { CORRIDORS } from "@/lib/corridors";
import { formatMoney } from "@/lib/format";
import { supabaseBrowser } from "@/lib/supabase/client";
import { IncomeEditor, ObligationEditor } from "./Editors";
import { COUNTRY_CURRENCY, COUNTRY_HUB, defaultIncomes, defaultObligations } from "./templates";

type StepKey = "destination" | "studies" | "work" | "funding" | "savings" | "obligations" | "income" | "review";

const FLOWS: Record<Segment, StepKey[]> = {
  student: ["destination", "studies", "funding", "obligations", "income", "review"],
  nri: ["destination", "work", "savings", "obligations", "income", "review"],
};

const COUNTRY_ORDER: CountryCode[] = ["GB", "US", "CA", "AU", "DE", "AE"];

// Template rows are remembered so switching destination can replace them; any edit creates a
// new row object, which marks the list as the user's own.
const templateRows = new WeakSet<object>();
const tagged = <T extends object>(rows: T[]) => (rows.forEach((r) => templateRows.add(r)), rows);
const isTemplate = (rows: object[]) => rows.length > 0 && rows.every((r) => templateRows.has(r));

type Draft = Partial<Omit<Profile, "savings_balance" | "lrs_used_this_fy_usd">> & {
  savings_balance?: string;
  lrs_used_this_fy_usd?: string;
};

export function Onboarding() {
  const t = useTranslations("onboarding");
  const tc = useTranslations("common");
  const params = useSearchParams();
  const router = useRouter();

  const [loaded, setLoaded] = useState(false);
  const [segment, setSegment] = useState<Segment>(params.get("segment") === "nri" ? "nri" : "student");
  const [stepIndex, setStepIndex] = useState(0);
  const [direction, setDirection] = useState(1);
  const [draft, setDraft] = useState<Draft>({});
  const [obligations, setObligations] = useState<ObligationInput[]>([]);
  const [incomes, setIncomes] = useState<IncomeInput[]>([]);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const steps = FLOWS[segment];
  const step = steps[stepIndex];
  const currency = draft.residence_country ? COUNTRY_CURRENCY[draft.residence_country] : "GBP";

  // Restore any saved progress; otherwise seed from the sign-up choice.
  useEffect(() => {
    (async () => {
      try {
        const me = await api<MeResponse>("/me");
        const { data } = await supabaseBrowser().auth.getUser();
        const metaSegment = data.user?.user_metadata?.segment as Segment | undefined;
        const seg = me.profile.segment ?? (params.get("segment") as Segment | null) ?? metaSegment ?? "student";
        setSegment(seg === "nri" ? "nri" : "student");
        const corridor = params.get("corridor");
        const countryFromCorridor = CORRIDORS.find((c) => c.currency === corridor)?.countryCode as CountryCode | undefined;
        setDraft({
          ...me.profile,
          full_name: me.profile.full_name ?? (data.user?.user_metadata?.full_name as string | undefined) ?? null,
          residence_country: me.profile.residence_country ?? countryFromCorridor ?? null,
          savings_balance: me.profile.savings_balance ?? undefined,
          lrs_used_this_fy_usd: me.profile.lrs_used_this_fy_usd ?? undefined,
        });
        const restoredCountry = me.profile.residence_country ?? countryFromCorridor;
        const restoredSeg = seg === "nri" ? "nri" : "student";
        const ccy = restoredCountry ? COUNTRY_CURRENCY[restoredCountry] : null;
        const manual = me.obligations.filter((o) => o.source === "manual");
        if (manual.length) setObligations(manual);
        else if (ccy) setObligations(tagged(defaultObligations(restoredSeg, ccy)));
        if (me.incomes.length) setIncomes(me.incomes);
        else if (ccy) setIncomes(tagged(defaultIncomes(restoredSeg, ccy)));
        setStepIndex(Math.min(me.profile.onboarding_step, FLOWS[seg === "nri" ? "nri" : "student"].length - 1));
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setLoaded(true);
      }
    })();
  }, [params]);

  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => {
    setDraft((d) => ({ ...d, [key]: value }));
    // Choosing a destination pre-fills obligations and income typical for that corridor,
    // unless the user already has their own list.
    if (key === "residence_country" && value) {
      const ccy = COUNTRY_CURRENCY[value as CountryCode];
      setObligations((cur) => (cur.length && !isTemplate(cur) ? cur : tagged(defaultObligations(segment, ccy))));
      setIncomes((cur) => (cur.length && !isTemplate(cur) ? cur : tagged(defaultIncomes(segment, ccy))));
    }
  };

  const canContinue = useMemo(() => {
    if (step === "destination") return Boolean(draft.residence_country);
    if (step === "obligations") return obligations.every((o) => o.label && Number(o.amount) > 0 && o.next_due_date);
    if (step === "income") return incomes.every((i) => i.label && Number(i.amount) > 0);
    return true;
  }, [step, draft.residence_country, obligations, incomes]);

  async function saveStep(nextIndex: number) {
    setBusy(true);
    setError(null);
    try {
      const profilePatch: Record<string, unknown> = { segment, onboarding_step: nextIndex };
      if (step === "destination") {
        Object.assign(profilePatch, {
          full_name: draft.full_name || null,
          residence_country: draft.residence_country,
          residence_city: draft.residence_city || COUNTRY_HUB[draft.residence_country as CountryCode],
          home_city: draft.home_city || null,
        });
      } else if (step === "studies") {
        Object.assign(profilePatch, {
          institution: draft.institution || null,
          course: draft.course || null,
          course_start: draft.course_start || null,
          course_end: draft.course_end || null,
        });
      } else if (step === "work") {
        Object.assign(profilePatch, {
          employer: draft.employer || null,
          visa_status: draft.visa_status || null,
          has_nre: Boolean(draft.has_nre),
          has_nro: Boolean(draft.has_nro),
          india_days_this_fy: draft.india_days_this_fy ?? null,
        });
      } else if (step === "funding" || step === "savings") {
        Object.assign(profilePatch, {
          funding_sources: draft.funding_sources ?? [],
          savings_balance: draft.savings_balance ? draft.savings_balance : null,
          savings_currency: draft.savings_currency || currency,
          lrs_used_this_fy_usd: draft.lrs_used_this_fy_usd ? draft.lrs_used_this_fy_usd : null,
        });
      } else if (step === "obligations") {
        await api("/obligations", { method: "PUT", body: obligations });
      } else if (step === "income") {
        await api("/incomes", { method: "PUT", body: incomes });
      }
      await api("/me/profile", { method: "PATCH", body: profilePatch });
      if (steps[nextIndex] === "review") setOverview(await api<Overview>("/finance/overview"));
      setDirection(1);
      setStepIndex(nextIndex);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function finish() {
    setBusy(true);
    try {
      await api("/me/profile", { method: "PATCH", body: { onboarding_completed: true } });
      router.push("/app");
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  const goBack = () => {
    setDirection(-1);
    setStepIndex((i) => Math.max(0, i - 1));
  };

  return (
    <div className="grid min-h-dvh lg:grid-cols-[320px_1fr]">
      <aside className="border-b border-line px-5 py-5 lg:border-b-0 lg:border-r lg:px-10 lg:py-10">
        <Wordmark size="sm" />
        <ol className="mt-6 flex gap-1.5 lg:mt-16 lg:flex-col lg:gap-0">
          {steps.map((s, i) => (
            <li key={s} className="flex-1 lg:flex-none">
              <span className="block h-0.5 rounded-full bg-line lg:hidden">
                <motion.span
                  className="block h-full rounded-full bg-blue"
                  initial={false}
                  animate={{ width: i <= stepIndex ? "100%" : "0%" }}
                  transition={{ duration: 0.5 }}
                />
              </span>
              <span
                className={cn(
                  "hidden items-center gap-4 border-l py-3 pl-5 text-[14px] transition-colors duration-500 lg:flex",
                  i === stepIndex ? "border-blue text-fg" : i < stepIndex ? "border-blue/40 text-fg-muted" : "border-line text-fg-faint",
                )}
              >
                <span className="num font-mono text-[11px]">{String(i + 1).padStart(2, "0")}</span>
                {t(`steps.${s}`)}
              </span>
            </li>
          ))}
        </ol>
      </aside>

      <main className="flex flex-col px-5 py-8 sm:px-10 lg:px-16 lg:py-14">
        <p className="text-[12px] text-fg-faint">{t("stepOf", { n: stepIndex + 1, total: steps.length })}</p>
        <div className="relative mt-4 flex-1">
          {!loaded ? (
            <p className="text-fg-faint">{tc("loading")}</p>
          ) : (
            <AnimatePresence mode="wait" custom={direction}>
              <motion.section
                key={step}
                custom={direction}
                initial={{ opacity: 0, x: direction * 40, filter: "blur(4px)" }}
                animate={{ opacity: 1, x: 0, filter: "blur(0px)" }}
                exit={{ opacity: 0, x: direction * -40, filter: "blur(4px)" }}
                transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
                className={step === "obligations" || step === "income" ? "max-w-[1080px]" : "max-w-[760px]"}
              >
                {step === "destination" && (
                  <DestinationStep segment={segment} draft={draft} set={set} />
                )}
                {step === "studies" && <StudiesStep draft={draft} set={set} />}
                {step === "work" && <WorkStep draft={draft} set={set} />}
                {(step === "funding" || step === "savings") && (
                  <FundingStep segment={segment} draft={draft} set={set} currency={currency} />
                )}
                {step === "obligations" && (
                  <>
                    <StepTitle title={t("obligations.title")} body={t("obligations.body")} />
                    <ObligationEditor value={obligations} onChange={setObligations} currency={currency} />
                  </>
                )}
                {step === "income" && (
                  <>
                    <StepTitle title={t("income.title")} body={t("income.body")} />
                    <IncomeEditor value={incomes} onChange={setIncomes} currency={currency} />
                  </>
                )}
                {step === "review" && <ReviewStep overview={overview} />}
              </motion.section>
            </AnimatePresence>
          )}
        </div>

        {error && (
          <p className="mt-6 text-[13px] text-negative" role="alert">
            {error}
          </p>
        )}
        <div className="mt-10 flex max-w-[1080px] items-center justify-between border-t border-line pt-6">
          <Button variant="ghost" onClick={goBack} disabled={stepIndex === 0 || busy}>
            ← {tc("back")}
          </Button>
          {step === "review" ? (
            <Button size="lg" onClick={finish} disabled={busy}>
              {t("finish")} →
            </Button>
          ) : (
            <Button size="lg" onClick={() => saveStep(stepIndex + 1)} disabled={!canContinue || busy}>
              {busy ? t("saving") : tc("continue")} →
            </Button>
          )}
        </div>
      </main>
    </div>
  );
}

function StepTitle({ title, body }: { title: string; body?: string }) {
  return (
    <header className="mb-10">
      <h1 className="font-serif text-[clamp(2rem,4vw,3.25rem)] leading-[1.04]">{title}</h1>
      {body && <p className="mt-4 max-w-[36rem] text-[15px] text-fg-muted">{body}</p>}
    </header>
  );
}

type StepProps = { draft: Draft; set: <K extends keyof Draft>(key: K, value: Draft[K]) => void };

function DestinationStep({ segment, draft, set }: StepProps & { segment: Segment }) {
  const t = useTranslations("onboarding.destination");
  const ta = useTranslations("auth");
  const tCountry = useTranslations("countries");
  const locale = useLocale();
  return (
    <>
      <StepTitle title={segment === "student" ? t("title") : t("titleNri")} />
      <div className="grid gap-px overflow-hidden rounded-2xl border border-line bg-line sm:grid-cols-2">
        {COUNTRY_ORDER.map((code) => {
          const corridor = CORRIDORS.find((c) => c.countryCode === code)!;
          const active = draft.residence_country === code;
          return (
            <button
              key={code}
              type="button"
              onClick={() => set("residence_country", code)}
              aria-pressed={active}
              className={cn(
                "group flex items-center justify-between bg-ink-950 px-5 py-4 text-left transition-colors duration-300",
                active ? "bg-navy-900" : "hover:bg-ink-900",
              )}
            >
              <span>
                <span className="block text-[15px] text-fg">{tCountry(code)}</span>
                <span className="mt-0.5 block text-[12px] text-fg-faint">
                  {locale === "hi" ? corridor.hub.nameHi : corridor.hub.name}
                </span>
              </span>
              <span
                className={cn(
                  "num rounded-full border px-2 py-0.5 font-mono text-[11px] transition-colors",
                  active ? "border-blue bg-blue text-ink-950" : "border-line text-fg-faint",
                )}
              >
                INR → {corridor.currency}
              </span>
            </button>
          );
        })}
      </div>
      <div className="mt-10 grid gap-8 sm:grid-cols-3">
        <Field label={ta("fullName")} value={draft.full_name ?? ""} onChange={(e) => set("full_name", e.target.value)} />
        <Field
          label={t("city")}
          value={draft.residence_city ?? ""}
          placeholder={draft.residence_country ? COUNTRY_HUB[draft.residence_country] : ""}
          onChange={(e) => set("residence_city", e.target.value)}
        />
        <Field label={t("homeCity")} value={draft.home_city ?? ""} placeholder="Jaipur" onChange={(e) => set("home_city", e.target.value)} />
      </div>
    </>
  );
}

function StudiesStep({ draft, set }: StepProps) {
  const t = useTranslations("onboarding.studies");
  return (
    <>
      <StepTitle title={t("title")} />
      <div className="grid gap-8 sm:grid-cols-2">
        <Field label={t("institution")} value={draft.institution ?? ""} onChange={(e) => set("institution", e.target.value)} />
        <Field label={t("course")} value={draft.course ?? ""} onChange={(e) => set("course", e.target.value)} />
        <Field label={t("start")} type="date" value={draft.course_start ?? ""} onChange={(e) => set("course_start", e.target.value)} />
        <Field label={t("end")} type="date" value={draft.course_end ?? ""} onChange={(e) => set("course_end", e.target.value)} />
      </div>
    </>
  );
}

function WorkStep({ draft, set }: StepProps) {
  const t = useTranslations("onboarding.work");
  return (
    <>
      <StepTitle title={t("title")} />
      <div className="grid gap-8 sm:grid-cols-2">
        <Field label={t("employer")} value={draft.employer ?? ""} onChange={(e) => set("employer", e.target.value)} />
        <Field label={t("visa")} value={draft.visa_status ?? ""} onChange={(e) => set("visa_status", e.target.value)} />
        <Field
          label={t("days")}
          hint={t("daysHint")}
          type="number"
          min={0}
          max={366}
          value={draft.india_days_this_fy ?? ""}
          onChange={(e) => set("india_days_this_fy", e.target.value === "" ? null : Number(e.target.value))}
        />
      </div>
      <div className="mt-10 flex flex-wrap gap-3">
        <Toggle label={t("nre")} checked={Boolean(draft.has_nre)} onChange={(v) => set("has_nre", v)} />
        <Toggle label={t("nro")} checked={Boolean(draft.has_nro)} onChange={(v) => set("has_nro", v)} />
      </div>
    </>
  );
}

function FundingStep({ segment, draft, set, currency }: StepProps & { segment: Segment; currency: string }) {
  const t = useTranslations("onboarding.funding");
  const ts = useTranslations("onboarding.savingsStep");
  const sources = draft.funding_sources ?? [];
  const toggle = (s: string) =>
    set("funding_sources", sources.includes(s) ? sources.filter((x) => x !== s) : [...sources, s]);
  return (
    <>
      <StepTitle title={segment === "student" ? t("title") : ts("title")} />
      {segment === "student" && (
        <fieldset className="mb-10">
          <legend className="text-[12px] text-fg-faint">{t("sources")}</legend>
          <div className="mt-3 flex flex-wrap gap-2">
            {(["loan", "family", "scholarship", "savings", "partTime"] as const).map((s) => (
              <Toggle key={s} label={t(s)} checked={sources.includes(s)} onChange={() => toggle(s)} />
            ))}
          </div>
        </fieldset>
      )}
      <div className="grid gap-8 sm:grid-cols-[2fr_1fr]">
        <Field
          label={t("balance")}
          type="number"
          min={0}
          inputMode="decimal"
          value={draft.savings_balance ?? ""}
          onChange={(e) => set("savings_balance", e.target.value)}
        />
        <SelectField
          label={t("currency")}
          value={draft.savings_currency ?? currency}
          onChange={(e) => set("savings_currency", e.target.value)}
          options={[currency, "INR"].map((c) => ({ value: c, label: c }))}
        />
      </div>
      <Field
        className="mt-8"
        label={t("lrs")}
        hint={t("lrsHint")}
        type="number"
        min={0}
        prefix="$"
        value={draft.lrs_used_this_fy_usd ?? ""}
        onChange={(e) => set("lrs_used_this_fy_usd", e.target.value)}
      />
    </>
  );
}

function ReviewStep({ overview }: { overview: Overview | null }) {
  const t = useTranslations("onboarding.review");
  const tc = useTranslations("common");
  const locale = useLocale();
  if (!overview) return <p className="text-fg-faint">{tc("loading")}</p>;
  const c = overview.cashflow;
  const base = overview.base_currency;
  const fmt = (n: number) => formatMoney(n, base, locale);
  const runway = c.runway_months ? Number(c.runway_months) : null;
  return (
    <>
      <StepTitle title={t("title")} body={t("body")} />
      <dl className="grid grid-cols-2 border-t border-line sm:grid-cols-4">
        <Metric label={t("monthlyIn")} value={<NumberTicker value={Number(c.monthly_income)} format={fmt} />} />
        <Metric label={t("monthlyOut")} value={<NumberTicker value={Number(c.monthly_outflow)} format={fmt} />} />
        <Metric
          label={t("surplus")}
          value={<NumberTicker value={Number(c.monthly_surplus)} format={fmt} />}
          tone={Number(c.monthly_surplus) < 0 ? "neg" : "pos"}
        />
        <Metric
          label={t("runway")}
          value={runway === null ? <span className="text-[1.1rem] text-positive">{t("healthy")}</span> : t("months", { n: runway })}
        />
      </dl>
      <div className="mt-10">
        <div className="flex items-center justify-between">
          <p className="text-[12px] text-fg-faint">{t("next90")}</p>
          <SimulatedBadge label={tc("simulatedRate")} />
        </div>
        <ul className="mt-3 divide-y divide-line border-y border-line">
          {overview.upcoming.slice(0, 6).map((i) => (
            <li key={`${i.obligation_id}-${i.due_date}`} className="flex items-center justify-between gap-4 py-3 text-[14px]">
              <span className="num w-24 shrink-0 font-mono text-[12px] text-fg-faint">{i.due_date}</span>
              <span className="flex-1 truncate">{i.label}</span>
              <span className="num text-fg-muted">{formatMoney(i.amount, i.currency, locale)}</span>
              <span className="num hidden w-28 text-right text-fg-faint sm:block">
                {i.currency === "INR" ? "" : formatMoney(i.amount_inr, "INR", locale)}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}

function Metric({ label, value, tone }: { label: string; value: React.ReactNode; tone?: "pos" | "neg" }) {
  return (
    <div className="border-b border-line py-5 pr-4 sm:border-b-0">
      <dt className="text-[12px] text-fg-faint">{label}</dt>
      <dd
        className={cn(
          "num mt-2 font-serif text-[1.75rem] leading-none",
          tone === "neg" && "text-negative",
          tone === "pos" && "text-positive",
        )}
      >
        {value}
      </dd>
    </div>
  );
}

export function Toggle({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className={cn(
        "flex items-center gap-2.5 rounded-full border px-4 py-2 text-[13px] transition-colors duration-300",
        checked ? "border-blue bg-blue/10 text-fg" : "border-line text-fg-muted hover:border-line-strong",
      )}
    >
      <span className={cn("size-1.5 rounded-full transition-colors", checked ? "bg-blue" : "bg-fg-faint")} />
      {label}
    </button>
  );
}
