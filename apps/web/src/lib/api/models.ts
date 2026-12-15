export type Segment = "student" | "nri";
export type Frequency = "one_time" | "weekly" | "monthly" | "quarterly" | "semester" | "annual";
export type Direction = "india_to_abroad" | "abroad_to_india" | "abroad_local" | "india_local";
export type CountryCode = "GB" | "US" | "CA" | "AE" | "AU" | "DE";
export type ObligationCategory =
  | "tuition"
  | "rent"
  | "living"
  | "insurance"
  | "education_loan_emi"
  | "home_loan_emi"
  | "family_support"
  | "sip"
  | "property_tax"
  | "utilities"
  | "visa_fees"
  | "other";
export type IncomeKind =
  | "salary"
  | "stipend"
  | "part_time"
  | "family_support"
  | "scholarship"
  | "rental"
  | "interest"
  | "other";

export type Profile = {
  id: string;
  email: string | null;
  segment: Segment | null;
  full_name: string | null;
  residence_country: CountryCode | null;
  residence_city: string | null;
  base_currency: string | null;
  home_city: string | null;
  institution: string | null;
  course: string | null;
  course_start: string | null;
  course_end: string | null;
  funding_sources: string[] | null;
  employer: string | null;
  visa_status: string | null;
  has_nre: boolean | null;
  has_nro: boolean | null;
  india_days_this_fy: number | null;
  savings_balance: string | null;
  savings_currency: string | null;
  lrs_used_this_fy_usd: string | null;
  language: string;
  onboarding_step: number;
  onboarding_completed: boolean;
};

export type ObligationInput = {
  label: string;
  category: ObligationCategory;
  amount: string;
  currency: string;
  frequency: Frequency;
  next_due_date: string;
  end_date?: string | null;
  direction: Direction;
  payee?: string | null;
  notes?: string | null;
};

export type Obligation = ObligationInput & {
  id: string;
  source: string;
  source_document_id: string | null;
  active: boolean;
  created_at: string;
};

export type IncomeInput = {
  label: string;
  kind: IncomeKind;
  amount: string;
  currency: string;
  frequency: Frequency;
  location: "india" | "abroad";
};

export type Income = IncomeInput & { id: string };

export type MeResponse = { profile: Profile; obligations: Obligation[]; incomes: Income[] };

export type CalendarItem = {
  obligation_id: string;
  label: string;
  category: string;
  due_date: string;
  amount: string;
  currency: string;
  amount_inr: string;
  direction: Direction;
};

export type Overview = {
  as_of: string;
  base_currency: string;
  simulated: boolean;
  rates: Record<string, string>;
  cashflow: {
    base_currency: string;
    monthly_income: string;
    monthly_outflow: string;
    monthly_surplus: string;
    savings: string;
    runway_months: string | null;
    upcoming_90d_total: string;
    one_time_next_12m: string;
  };
  calendar: {
    month: string;
    total_inr: string;
    total_base: string;
    by_direction_inr: Record<Direction, string>;
    items: CalendarItem[];
  }[];
  upcoming: CalendarItem[];
  exposure: { currency: string; amount_foreign_12m: string; amount_inr_12m: string; rate: string | null }[];
  flows: { currency: string; outbound_inr_12m: string; inbound_inr_12m: string }[];
  lrs: { used_usd: string; limit_usd: string; headroom_usd: string; rule_id: string };
};

export type QuoteLine = { key: string; label: string; amount_inr: string; rule_id: string | null };

export type Quote = {
  currency: string;
  amount_foreign: string;
  mid_rate: string;
  applied_rate: string;
  effective_rate: string;
  converted_inr: string;
  markup_inr: string;
  fee_inr: string;
  gst_inr: string;
  tcs_inr: string;
  total_inr: string;
  lines: QuoteLine[];
  limit: Record<string, unknown>;
  warnings: string[];
  rule_ids: string[];
  scheme: string;
  purpose: string;
  simulated: boolean;
  disclaimer: string;
};

export type ComplianceItem = {
  id: string;
  label: string;
  status: "ok" | "warning" | "action_required";
  detail: string;
  rule_id: string | null;
};

export type PaymentStatus =
  | "draft"
  | "quoted"
  | "compliance_checked"
  | "consented"
  | "simulated_submitted"
  | "simulated_processing"
  | "simulated_settled"
  | "cancelled";

export type PaymentIntent = {
  id: string;
  obligation_id: string | null;
  purpose: string;
  direction: string;
  currency: string;
  amount_foreign: string;
  amount_inr: string | null;
  quote: Quote | null;
  compliance: { items: ComplianceItem[]; blocking: boolean } | null;
  status: PaymentStatus;
  simulated: boolean;
  partner: string | null;
  consent_id: string | null;
  created_at: string;
  updated_at: string;
  events?: { status: PaymentStatus; note: string | null; created_at: string }[];
  disclaimer: string;
};

export type DocStatus = "uploaded" | "processing" | "extracted" | "confirmed" | "failed";

export type DocumentOut = {
  id: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  status: DocStatus;
  doc_type: string | null;
  ocr_method: string | null;
  ocr_confidence: string | null;
  page_count: number | null;
  error: string | null;
  created_at: string;
  summary?: string | null;
};

export type ExtractedField = {
  name: string;
  label: string;
  value: string | number | null;
  confidence: number;
  page: number | null;
  snippet: string | null;
  bbox: number[] | null;
};

export type DocumentDetail = {
  document: DocumentOut;
  extraction: {
    id: string;
    doc_type: string;
    fields: ExtractedField[];
    summary: string | null;
    suggested_obligations: ObligationInput[];
    suggested_incomes: IncomeInput[];
    model: string | null;
    confirmed_at: string | null;
  } | null;
  preview_url: string | null;
  page_urls: string[];
};
