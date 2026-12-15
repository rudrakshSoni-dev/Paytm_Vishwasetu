"use client";

import { forwardRef, useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

type FieldProps = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  hint?: string;
  error?: string;
  suffix?: ReactNode;
  prefix?: ReactNode;
};

/** Underlined editorial field: label above, hairline below, focus draws the line in blue. */
export const Field = forwardRef<HTMLInputElement, FieldProps>(function Field(
  { label, hint, error, suffix, prefix, className, id, ...props },
  ref,
) {
  const autoId = useId();
  const inputId = id ?? autoId;
  return (
    <label htmlFor={inputId} className={cn("group block", className)}>
      <span className="flex items-baseline justify-between text-[12px] text-fg-faint">
        {label}
        {hint && !error && <span className="text-[11px]">{hint}</span>}
        {error && <span className="text-[11px] text-negative">{error}</span>}
      </span>
      <span
        className={cn(
          "relative mt-1.5 flex items-center gap-2 border-b transition-colors duration-300",
          error ? "border-negative/60" : "border-line-strong group-focus-within:border-blue",
        )}
      >
        {prefix && <span className="num font-mono text-[13px] text-fg-faint">{prefix}</span>}
        <input
          ref={ref}
          id={inputId}
          className="w-full bg-transparent py-2.5 text-[15px] text-fg placeholder:text-fg-faint/60 focus:outline-none [&::-webkit-calendar-picker-indicator]:invert-[0.6]"
          aria-invalid={Boolean(error)}
          {...props}
        />
        {suffix && <span className="shrink-0 text-[12px] text-fg-faint">{suffix}</span>}
      </span>
    </label>
  );
});

type SelectProps = SelectHTMLAttributes<HTMLSelectElement> & { label: string; options: { value: string; label: string }[] };

export function SelectField({ label, options, className, id, ...props }: SelectProps) {
  const autoId = useId();
  const selectId = id ?? autoId;
  return (
    <label htmlFor={selectId} className={cn("group block", className)}>
      <span className="text-[12px] text-fg-faint">{label}</span>
      <span className="relative mt-1.5 flex items-center border-b border-line-strong transition-colors group-focus-within:border-blue">
        <select
          id={selectId}
          className="w-full appearance-none bg-transparent py-2.5 pr-6 text-[15px] text-fg focus:outline-none [&>option]:bg-ink-900"
          {...props}
        >
          {options.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
        <svg viewBox="0 0 16 16" className="pointer-events-none absolute right-0 size-3.5 text-fg-faint" fill="none" aria-hidden>
          <path d="m4 6 4 4 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      </span>
    </label>
  );
}
