import type { CountryCode, IncomeInput, ObligationInput, Segment } from "@/lib/api/models";

export const COUNTRY_CURRENCY: Record<CountryCode, string> = {
  GB: "GBP",
  US: "USD",
  CA: "CAD",
  AE: "AED",
  AU: "AUD",
  DE: "EUR",
};

export const COUNTRY_HUB: Record<CountryCode, string> = {
  GB: "London",
  US: "New York",
  CA: "Toronto",
  AE: "Dubai",
  AU: "Sydney",
  DE: "Frankfurt",
};

/** Typical starting amounts per corridor. Users edit these during onboarding. */
const STUDENT: Record<string, { tuition: number; rent: number; living: number; insurance: number; partTime: number }> = {
  GBP: { tuition: 14250, rent: 1150, living: 450, insurance: 0, partTime: 900 },
  USD: { tuition: 22000, rent: 1400, living: 600, insurance: 2400, partTime: 800 },
  CAD: { tuition: 17000, rent: 1300, living: 550, insurance: 900, partTime: 1000 },
  AUD: { tuition: 21000, rent: 1600, living: 650, insurance: 650, partTime: 1400 },
  EUR: { tuition: 1500, rent: 650, living: 400, insurance: 1450, partTime: 520 },
  AED: { tuition: 30000, rent: 3500, living: 1500, insurance: 1200, partTime: 0 },
};
const NRI: Record<string, { rent: number; salary: number }> = {
  AED: { rent: 7500, salary: 32000 },
  USD: { rent: 2800, salary: 9500 },
  GBP: { rent: 1900, salary: 5200 },
  CAD: { rent: 2400, salary: 7800 },
  AUD: { rent: 2600, salary: 9000 },
  EUR: { rent: 1400, salary: 5000 },
};

const iso = (d: Date) => d.toISOString().slice(0, 10);

function nextFirstOfMonth(from = new Date()) {
  return new Date(Date.UTC(from.getUTCFullYear(), from.getUTCMonth() + 1, 1));
}

function daysFromNow(n: number) {
  const d = new Date();
  d.setUTCDate(d.getUTCDate() + n);
  return d;
}

export function defaultObligations(segment: Segment, currency: string): ObligationInput[] {
  const first = iso(nextFirstOfMonth());
  if (segment === "student") {
    const s = STUDENT[currency] ?? STUDENT.GBP;
    const rows: ObligationInput[] = [
      { label: "Tuition instalment", category: "tuition", amount: String(s.tuition), currency, frequency: "semester", next_due_date: iso(daysFromNow(38)), direction: "india_to_abroad" },
      { label: "Rent", category: "rent", amount: String(s.rent), currency, frequency: "monthly", next_due_date: first, direction: "abroad_local" },
      { label: "Groceries & transport", category: "living", amount: String(s.living), currency, frequency: "monthly", next_due_date: first, direction: "abroad_local" },
      { label: "Education-loan EMI", category: "education_loan_emi", amount: "38400", currency: "INR", frequency: "monthly", next_due_date: iso(daysFromNow(10)), direction: "india_local" },
    ];
    if (s.insurance) {
      rows.push({ label: "Health insurance", category: "insurance", amount: String(s.insurance), currency, frequency: "annual", next_due_date: iso(daysFromNow(120)), direction: "abroad_local" });
    }
    return rows;
  }
  const n = NRI[currency] ?? NRI.AED;
  return [
    { label: "Support for parents", category: "family_support", amount: "60000", currency: "INR", frequency: "monthly", next_due_date: iso(daysFromNow(6)), direction: "abroad_to_india" },
    { label: "Home-loan EMI", category: "home_loan_emi", amount: "52000", currency: "INR", frequency: "monthly", next_due_date: iso(daysFromNow(12)), direction: "india_local" },
    { label: "Mutual fund SIP", category: "sip", amount: "25000", currency: "INR", frequency: "monthly", next_due_date: iso(daysFromNow(15)), direction: "india_local" },
    { label: "Rent", category: "rent", amount: String(n.rent), currency, frequency: "monthly", next_due_date: first, direction: "abroad_local" },
    { label: "Property tax", category: "property_tax", amount: "18000", currency: "INR", frequency: "annual", next_due_date: iso(daysFromNow(95)), direction: "india_local" },
  ];
}

export function defaultIncomes(segment: Segment, currency: string): IncomeInput[] {
  if (segment === "student") {
    const s = STUDENT[currency] ?? STUDENT.GBP;
    const rows: IncomeInput[] = [
      { label: "Support from family", kind: "family_support", amount: "50000", currency: "INR", frequency: "monthly", location: "india" },
    ];
    if (s.partTime) rows.push({ label: "Part-time job", kind: "part_time", amount: String(s.partTime), currency, frequency: "monthly", location: "abroad" });
    return rows;
  }
  const n = NRI[currency] ?? NRI.AED;
  return [
    { label: "Salary", kind: "salary", amount: String(n.salary), currency, frequency: "monthly", location: "abroad" },
    { label: "Rent from Jaipur flat", kind: "rental", amount: "22000", currency: "INR", frequency: "monthly", location: "india" },
  ];
}
