"use client";

import { AnimatePresence, motion } from "motion/react";
import { useTranslations } from "next-intl";
import type {
  Direction,
  Frequency,
  IncomeInput,
  IncomeKind,
  ObligationCategory,
  ObligationInput,
} from "@/lib/api/models";

const FREQUENCIES: Frequency[] = ["monthly", "semester", "quarterly", "annual", "one_time", "weekly"];
const DIRECTIONS: Direction[] = ["india_to_abroad", "abroad_local", "india_local", "abroad_to_india"];
const CATEGORIES: ObligationCategory[] = [
  "tuition",
  "rent",
  "living",
  "insurance",
  "education_loan_emi",
  "home_loan_emi",
  "family_support",
  "sip",
  "property_tax",
  "utilities",
  "visa_fees",
  "other",
];
const INCOME_KINDS: IncomeKind[] = ["salary", "stipend", "part_time", "family_support", "scholarship", "rental", "interest", "other"];

const cellBase =
  "border-b border-line bg-transparent py-2 text-[14px] text-fg transition-colors focus:border-blue focus:outline-none [&>option]:bg-ink-900 [&::-webkit-calendar-picker-indicator]:invert-[0.6]";
const cellInput = `${cellBase} w-full min-w-0`;

export function ObligationEditor({
  value,
  onChange,
  currency,
}: {
  value: ObligationInput[];
  onChange: (rows: ObligationInput[]) => void;
  currency: string;
}) {
  const t = useTranslations("onboarding.obligations");
  const te = useTranslations("enums");
  const update = (i: number, patch: Partial<ObligationInput>) =>
    onChange(value.map((row, idx) => (idx === i ? { ...row, ...patch } : row)));
  const remove = (i: number) => onChange(value.filter((_, idx) => idx !== i));
  const add = () =>
    onChange([
      ...value,
      {
        label: "",
        category: "other",
        amount: "",
        currency,
        frequency: "monthly",
        next_due_date: new Date(Date.now() + 14 * 864e5).toISOString().slice(0, 10),
        direction: "abroad_local",
      },
    ]);

  return (
    <div className="@container">
      <div className="hidden grid-cols-[1.4fr_1.5fr_1.1fr_1.15fr_1.2fr_32px] gap-4 border-b border-line pb-2 text-[11px] uppercase tracking-[0.12em] text-fg-faint @3xl:grid">
        <span>{t("label")}</span>
        <span>{t("amount")}</span>
        <span>{t("frequency")}</span>
        <span>{t("nextDue")}</span>
        <span>{t("direction")}</span>
        <span />
      </div>
      <ul>
        <AnimatePresence initial={false}>
          {value.map((row, i) => (
            <motion.li
              key={i}
              layout
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.3 }}
              className="overflow-hidden border-b border-line"
            >
              <div className="grid grid-cols-2 gap-x-4 gap-y-2 py-4 @3xl:grid-cols-[1.4fr_1.5fr_1.1fr_1.15fr_1.2fr_32px] @3xl:items-end">
                <div className="col-span-2 @3xl:col-span-1">
                  <input
                    className={cellInput}
                    value={row.label}
                    placeholder={te(`category.${row.category}`)}
                    onChange={(e) => update(i, { label: e.target.value })}
                    aria-label={t("label")}
                  />
                  <select
                    className="mt-1 bg-transparent text-[11px] text-fg-faint focus:outline-none [&>option]:bg-ink-900"
                    value={row.category}
                    onChange={(e) => update(i, { category: e.target.value as ObligationCategory })}
                    aria-label="Category"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>
                        {te(`category.${c}`)}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex items-end gap-1.5">
                  <select
                    className={`${cellBase} num w-[4.5rem] shrink-0 font-mono text-[12px]`}
                    value={row.currency}
                    onChange={(e) => update(i, { currency: e.target.value })}
                    aria-label="Currency"
                  >
                    {[currency, "INR"].map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                  <input
                    className={`${cellInput} num`}
                    type="number"
                    min={0}
                    inputMode="decimal"
                    value={row.amount}
                    onChange={(e) => update(i, { amount: e.target.value })}
                    aria-label={t("amount")}
                  />
                </div>
                <select
                  className={cellInput}
                  value={row.frequency}
                  onChange={(e) => update(i, { frequency: e.target.value as Frequency })}
                  aria-label={t("frequency")}
                >
                  {FREQUENCIES.map((f) => (
                    <option key={f} value={f}>
                      {te(`frequency.${f}`)}
                    </option>
                  ))}
                </select>
                <input
                  className={`${cellInput} num`}
                  type="date"
                  value={row.next_due_date}
                  onChange={(e) => update(i, { next_due_date: e.target.value })}
                  aria-label={t("nextDue")}
                />
                <select
                  className={cellInput}
                  value={row.direction}
                  onChange={(e) => update(i, { direction: e.target.value as Direction })}
                  aria-label={t("direction")}
                >
                  {DIRECTIONS.map((d) => (
                    <option key={d} value={d}>
                      {te(`direction.${d}`)}
                    </option>
                  ))}
                </select>
                <RemoveButton label={t("remove")} onClick={() => remove(i)} />
              </div>
            </motion.li>
          ))}
        </AnimatePresence>
      </ul>
      {value.length === 0 && <p className="py-6 text-[14px] text-fg-faint">{t("empty")}</p>}
      <AddButton label={t("add")} onClick={add} />
    </div>
  );
}

export function IncomeEditor({
  value,
  onChange,
  currency,
}: {
  value: IncomeInput[];
  onChange: (rows: IncomeInput[]) => void;
  currency: string;
}) {
  const t = useTranslations("onboarding");
  const te = useTranslations("enums");
  const update = (i: number, patch: Partial<IncomeInput>) =>
    onChange(value.map((row, idx) => (idx === i ? { ...row, ...patch } : row)));
  return (
    <div className="@container">
      <ul>
        <AnimatePresence initial={false}>
          {value.map((row, i) => (
            <motion.li
              key={i}
              layout
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="overflow-hidden border-b border-line"
            >
              <div className="grid grid-cols-2 gap-x-4 gap-y-2 py-4 @3xl:grid-cols-[1.4fr_1.1fr_1.5fr_1.1fr_1fr_32px] @3xl:items-end">
                <input
                  className={`${cellInput} col-span-2 @3xl:col-span-1`}
                  value={row.label}
                  onChange={(e) => update(i, { label: e.target.value })}
                  placeholder={te(`income.${row.kind}`)}
                  aria-label={t("obligations.label")}
                />
                <select
                  className={cellInput}
                  value={row.kind}
                  onChange={(e) => update(i, { kind: e.target.value as IncomeKind })}
                  aria-label="Kind"
                >
                  {INCOME_KINDS.map((k) => (
                    <option key={k} value={k}>
                      {te(`income.${k}`)}
                    </option>
                  ))}
                </select>
                <div className="flex items-end gap-1.5">
                  <select
                    className={`${cellBase} num w-[4.5rem] shrink-0 font-mono text-[12px]`}
                    value={row.currency}
                    onChange={(e) => update(i, { currency: e.target.value })}
                    aria-label="Currency"
                  >
                    {[currency, "INR"].map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                  <input
                    className={`${cellInput} num`}
                    type="number"
                    min={0}
                    value={row.amount}
                    onChange={(e) => update(i, { amount: e.target.value })}
                    aria-label={t("obligations.amount")}
                  />
                </div>
                <select
                  className={cellInput}
                  value={row.frequency}
                  onChange={(e) => update(i, { frequency: e.target.value as Frequency })}
                  aria-label={t("obligations.frequency")}
                >
                  {FREQUENCIES.map((f) => (
                    <option key={f} value={f}>
                      {te(`frequency.${f}`)}
                    </option>
                  ))}
                </select>
                <select
                  className={cellInput}
                  value={row.location}
                  onChange={(e) => update(i, { location: e.target.value as "india" | "abroad" })}
                  aria-label="Location"
                >
                  {(["abroad", "india"] as const).map((l) => (
                    <option key={l} value={l}>
                      {te(`location.${l}`)}
                    </option>
                  ))}
                </select>
                <RemoveButton label={t("obligations.remove")} onClick={() => onChange(value.filter((_, idx) => idx !== i))} />
              </div>
            </motion.li>
          ))}
        </AnimatePresence>
      </ul>
      <AddButton
        label={t("income.add")}
        onClick={() =>
          onChange([...value, { label: "", kind: "other", amount: "", currency, frequency: "monthly", location: "abroad" }])
        }
      />
    </div>
  );
}

function RemoveButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className="justify-self-end rounded-full p-1.5 text-fg-faint transition-colors hover:bg-negative/10 hover:text-negative"
    >
      <svg viewBox="0 0 16 16" className="size-4" fill="none" aria-hidden>
        <path d="m4 4 8 8m0-8-8 8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    </button>
  );
}

function AddButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="mt-4 flex items-center gap-2 text-[13px] text-blue transition-colors hover:text-blue-soft"
    >
      <span className="flex size-5 items-center justify-center rounded-full border border-blue/50">+</span>
      {label}
    </button>
  );
}
