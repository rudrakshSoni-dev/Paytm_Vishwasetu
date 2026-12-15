const inrFormatters = new Map<string, Intl.NumberFormat>();

export function formatMoney(value: string | number, currency: string, locale = "en", digits = 0): string {
  const n = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(n)) return "—";
  const tag = currency === "INR" ? `${locale === "hi" ? "hi" : "en"}-IN` : locale === "hi" ? "hi-IN" : "en-GB";
  const key = `${tag}:${currency}:${digits}`;
  let f = inrFormatters.get(key);
  if (!f) {
    f = new Intl.NumberFormat(tag, {
      style: "currency",
      currency,
      maximumFractionDigits: digits,
      minimumFractionDigits: digits,
    });
    inrFormatters.set(key, f);
  }
  return f.format(n);
}

export function formatRate(value: string | number, digits = 2): string {
  const n = typeof value === "string" ? Number(value) : value;
  return Number.isFinite(n) ? n.toFixed(digits) : "—";
}

export function formatPct(value: string | number, digits = 2, signed = true): string {
  const n = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(n)) return "—";
  return `${signed && n > 0 ? "+" : ""}${n.toFixed(digits)}%`;
}

/** Compact INR, e.g. ₹3.4L, ₹1.2Cr — the way Indian users read large amounts. */
export function formatInrCompact(value: string | number): string {
  const n = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(n)) return "—";
  const abs = Math.abs(n);
  const sign = n < 0 ? "−" : "";
  if (abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(2)}Cr`;
  if (abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(2)}L`;
  return `${sign}₹${Math.round(abs).toLocaleString("en-IN")}`;
}

/** Short axis labels: £12K, AED 320K, ₹1.2L. */
export function formatCompactMoney(value: number, currency: string, locale = "en"): string {
  if (currency === "INR") return formatInrCompact(value);
  return new Intl.NumberFormat(locale === "hi" ? "hi-IN" : "en-GB", {
    style: "currency",
    currency,
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(value);
}
