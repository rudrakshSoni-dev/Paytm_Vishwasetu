# Paytm VishwaSetu · विश्वसेतु

**Your world. One financial journey.** An AI-powered cross-border financial companion for Indian students abroad and NRIs, built by Team SETUX.

VishwaSetu maps every obligation across India and the country you live in, plans it with audited multi-agent AI, simulates currency risk, reads your documents, and prepares each payment before you commit.

> **Prototype notice.** All FX rates are synthetic and labelled *Simulated*. Payments are prepared and simulated end to end; **no money moves**. A real transfer would run only through an authorised dealer bank or regulated partner, with the user's explicit consent. Regulatory summaries cite official sources but are for information only.

---

## What's inside

| Area | What it does |
|---|---|
| **Landing** | A scroll-driven story over an interactive R3F globe. Corridors run from India to London, New York, Toronto, Dubai, Sydney and Frankfurt. Clicking a city opens its corridor: simulated rate, sparkline, typical obligations and cited rules. EN / हिन्दी. |
| **Onboarding** | Separate student and NRI flows (6 steps each) that save after every step. Corridor-specific templates are pre-filled for the user to edit. Ends with a deterministic review: income, obligations, surplus and runway. |
| **Today** | A task-first dashboard: what's due next with "prepare payment" / "ask planner", a 12-month balance projection, the user's own corridor on the globe, LRS headroom, work-hour rules (students) or residency days and NRE/NRO routing (NRIs), and FX exposure. |
| **Planner** | A LangGraph multi-agent system streamed over SSE, with a live agent graph, node timeline, verified answer, citations, an approval card for proposed actions, and a per-run audit log. |
| **Documents** | Upload a PDF or image. Text is read via the PDF text layer, Tesseract (`eng+hin`) or the AI vision fallback, then turned into typed fields. Every field keeps its exact source snippet and bounding box, highlighted on the rendered page. Suggested obligations are added only after the user confirms. |
| **Forex** | Simulated rate history, 12-month exposure with ±5% impact, and a scenario simulator: shock, Monte-Carlo fan chart, and a replay of what waiting did historically. |
| **Payments** | Quote, then compliance checklist, then press-and-hold consent, then simulated partner submission with a live status timeline. Every fee line and check cites a rule. |
| **Inbox** | Deterministic reminders (due dates, FX moves, LRS usage, residency thresholds, unconfirmed documents), pushed live over Supabase Realtime. A Render cron job runs them hourly. |
| **Settings** | Profile, notification preferences, consent history, full JSON data export, and account deletion (storage, auth user and all rows). |

## Architecture

```
apps/web   Next.js 16 · React 19 · Tailwind v4 · Framer Motion · React Three Fiber · Recharts · next-intl (en, hi)
apps/api   FastAPI · LangGraph · Gemini (structured outputs) · SQLAlchemy async · Alembic · Tesseract/PyMuPDF/pdfplumber
supabase   Postgres + Auth + Storage + Realtime (local stack via the Supabase CLI; hosted in production)
e2e        Playwright (desktop journeys + phone-width layout checks)
```

- **Trust boundary.** The browser talks to Supabase only for auth and realtime. All business data goes through FastAPI, which verifies the Supabase JWT (JWKS or legacy HS256) on every request and scopes every query to the caller. RLS is enabled on every table as defence in depth. Documents live in a private bucket and are served only through 10-minute signed URLs.
- **Deterministic core.** `app/finance` (Decimal-only engine: calendar, cash flow, runway, EMI, remittance quote, GST and TCS) and `app/fx` (seeded synthetic series, shock, Monte-Carlo, replay) produce every number. Rule thresholds come from `regulatory_rules` rows, never from code constants.
- **Agents** (`app/agents`): orchestrator → profile, document, forex and compliance specialists (fanned out in parallel with `Send`) → planning → action → human approval (`interrupt`). The LLM never produces figures:
  - a **number-grounding validator** rejects any number in the narrative that isn't in a tool result (one retry, then a deterministic fallback);
  - the compliance agent may only cite `rule_id`s that exist in the database;
  - every node writes a PII-redacted `agent_audit_log` row with model, prompt hash, latency and tokens;
  - runs are checkpointed in Postgres.

## Run it locally

Prerequisites: Node 22 + pnpm, Python 3.12 + [uv](https://docs.astral.sh/uv/), and Docker (for the local Supabase stack and the OCR image).

```bash
pnpm install                         # web + e2e tooling
cd apps/api && uv sync && cd -       # API

npx supabase start                   # local Postgres/Auth/Storage/Realtime
npx supabase status -o env           # copy the values into the env files below
cp apps/api/.env.example apps/api/.env          # SUPABASE_URL, SERVICE_ROLE_KEY, JWT_SECRET, DATABASE_URL, GEMINI_API_KEY
cp apps/web/.env.example apps/web/.env.local    # NEXT_PUBLIC_SUPABASE_URL / ANON_KEY

cd apps/api
uv run alembic upgrade head          # schema, RLS, auth trigger, storage bucket, realtime publication
uv run python -m app.seed            # 14 cited regulatory rules + simulated FX history
uv run python -m app.demo_seed       # two onboarded demo users (needs DEMO_PASSWORD in .env)
cd -

pnpm dev:api                         # http://localhost:8100  (OpenAPI at /docs)
pnpm dev:web                         # http://localhost:3100
```

Demo accounts created by `app.demo_seed`: `ananya.demo@vishwasetu.app` (student, London) and `rahul.demo@vishwasetu.app` (NRI, Dubai). The password is whatever you set as `DEMO_PASSWORD`.

**Gemini models** (all overridable in `.env`):

| Setting | Default | Used for |
|---|---|---|
| `GEMINI_MODEL_ROUTER` | `gemini-3.5-flash-lite` | routing, action selection, document classification |
| `GEMINI_MODEL_REASONING` | `gemini-3.6-flash` | compliance, planning narrative, document field extraction |
| `GEMINI_MODEL_VISION` | `gemini-3.6-flash` | transcribing scanned pages |
| `GEMINI_MODEL_FALLBACK` | `gemini-3.1-flash-lite` | any call whose model is overloaded (429/5xx) or times out |

`GEMINI_THINKING_ROUTER` / `_REASONING` / `_VISION` set the thinking level (`minimal`, `low`, …). A model that rejects a level runs with its default.

Without `GEMINI_API_KEY`, here is what still works and what doesn't:
- The Planner reports a clear "key not configured" error instead of guessing.
- Text PDFs are still extracted with the deterministic heuristic.
- Scanned images need Tesseract, which is installed in the Docker image (`docker build -t vishwasetu-api apps/api`).

## Tests

```bash
pnpm test:api                                  # 137 pytest tests: finance engine, FX, rules, agents (fake LLM), documents, payments, notifications
cd apps/web && pnpm lint && pnpm typecheck && pnpm build
npx playwright install chromium                # once
pnpm test:e2e                                  # landing, student + NRI journeys, planner, phone-width layout, console errors
```

## Deploy

1. **Supabase (hosted).** Create a project and set `DATABASE_URL` (session pooler) in `apps/api/.env`. Then run `uv run alembic upgrade head && uv run python -m app.seed`. In Auth → URL configuration, add your Vercel URL as the site URL and `https://<vercel-domain>/auth/callback` as a redirect.
2. **Render (API + cron).** Create a Blueprint from `render.yaml`. It builds `apps/api/Dockerfile`, runs `vishwasetu-api` (health check `/health`) and runs the hourly `vishwasetu-reminders` cron. Fill the `vishwasetu-api-secrets` group, and set `CORS_ORIGINS` to `["https://<vercel-domain>"]`.
3. **Vercel (web).** Import the repo with **Root Directory `apps/web`**. Set `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_URL` (the Render URL) and `NEXT_PUBLIC_SITE_URL`.

## Regulatory data

`apps/api/app/rules/seed_data.py` holds the rule register:
- LRS limit, TCS on LRS remittances, GST on currency conversion, Form A2, Forms 15CA/15CB, NRO repatriation, NRE/NRO taxation and tax residency
- student work limits for the US, UK, Canada, Australia and Germany
- UAE personal tax

Each rule carries its official source URL, effective date and a `verify_with_ad_bank` flag. Two rules, the 2026 TCS rate changes and the renumbering of the 15CA thresholds, are flagged for verification because the final enacted wording could not be confirmed.
