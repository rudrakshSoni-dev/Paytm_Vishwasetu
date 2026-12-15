/** Hand-maintained mirrors of the FastAPI response models (regenerate with `pnpm gen:api-types`). */

export type CityOut = { name: string; lat: number; lng: number };

export type CorridorOut = {
  currency: string;
  country: string;
  country_name: string;
  hub: CityOut;
  rate: string;
  as_of: string;
  change_30d_pct: string;
  sparkline: string[];
  simulated: boolean;
};

export type CorridorsResponse = {
  origins: CityOut[];
  corridors: CorridorOut[];
  simulated: boolean;
  disclaimer: string;
};

export type BandPoint = { day: number; p5: string; p25: string; p50: string; p75: string; p95: string };

export type ScenarioResponse = {
  currency: string;
  amount_foreign: string;
  spot: string;
  as_of: string;
  base_inr: string;
  shock: { shock_pct: string; shocked_rate: string; shocked_inr: string; delta_inr: string } | null;
  bands: BandPoint[];
  inr_at_horizon: { p5: string; p50: string; p95: string };
  replay: { horizon_days: number; window_days: number; worst_pct: string; best_pct: string; median_pct: string };
  simulated: boolean;
  disclaimer: string;
};

export type RuleOut = {
  id: string;
  jurisdiction: string;
  category: string;
  title: string;
  summary: string;
  parameters: Record<string, unknown>;
  source_name: string;
  source_url: string;
  effective_from: string | null;
  verify_with_ad_bank: boolean;
  last_reviewed: string | null;
};
