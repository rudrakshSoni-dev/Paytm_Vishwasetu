"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Toggle } from "@/components/onboarding/Onboarding";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { useApi } from "@/hooks/use-api";
import { useRouter } from "@/i18n/navigation";
import { api, API_URL } from "@/lib/api/client";
import { supabaseBrowser } from "@/lib/supabase/client";
import { PageHeader } from "./AppShell";
import { useWorkspace } from "./workspace";

type Settings = {
  language: string;
  notify_obligations: boolean;
  notify_fx: boolean;
  notify_documents: boolean;
  fx_alert_threshold_pct: string;
  reminder_lead_days: number;
};
type Consent = { id: string; kind: string; text_version: string; created_at: string };

export function SettingsPage() {
  const t = useTranslations("settings");
  const ta = useTranslations("auth");
  const to = useTranslations("onboarding");
  const tc = useTranslations("common");
  const router = useRouter();
  const { me, refresh } = useWorkspace();
  const { data: settings, mutate } = useApi<Settings>("/settings");
  const { data: consents } = useApi<Consent[]>("/consents");
  const [edits, setEdits] = useState<Partial<Record<"full_name" | "residence_city" | "india_days_this_fy" | "savings_balance", string>>>({});
  // Unsaved edits sit on top of the loaded profile.
  const profile = {
    full_name: edits.full_name ?? me?.profile.full_name ?? "",
    residence_city: edits.residence_city ?? me?.profile.residence_city ?? "",
    india_days_this_fy: edits.india_days_this_fy ?? me?.profile.india_days_this_fy?.toString() ?? "",
    savings_balance: edits.savings_balance ?? me?.profile.savings_balance ?? "",
  };
  const setProfile = (fn: (p: typeof profile) => typeof profile) => setEdits(fn(profile));
  const [saved, setSaved] = useState<string | null>(null);
  const [confirmText, setConfirmText] = useState("");

  const flash = (k: string) => {
    setSaved(k);
    setTimeout(() => setSaved(null), 1800);
  };

  async function saveProfile() {
    await api("/me/profile", {
      method: "PATCH",
      body: {
        full_name: profile.full_name || null,
        residence_city: profile.residence_city || null,
        india_days_this_fy: profile.india_days_this_fy === "" ? null : Number(profile.india_days_this_fy),
        savings_balance: profile.savings_balance === "" ? null : profile.savings_balance,
      },
    });
    await refresh();
    setEdits({});
    flash("profile");
  }

  async function patchSettings(patch: Partial<Settings>) {
    const next = await api<Settings>("/settings", { method: "PATCH", body: patch });
    mutate(next);
    flash("notifications");
  }

  async function exportData() {
    const { data } = await supabaseBrowser().auth.getSession();
    const res = await fetch(`${API_URL}/me/export`, { headers: { Authorization: `Bearer ${data.session?.access_token}` } });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = Object.assign(document.createElement("a"), { href: url, download: "vishwasetu-export.json" });
    a.click();
    URL.revokeObjectURL(url);
  }

  async function deleteAccount() {
    await api("/me", { method: "DELETE" });
    await supabaseBrowser().auth.signOut();
    router.replace("/");
  }

  return (
    <div>
      <PageHeader kicker={t("kicker")} title={t("title")} />
      <div className="divide-y divide-line">
        <Block title={t("profile")} saved={saved === "profile"} savedLabel={t("saved")}>
          <div className="grid gap-8 sm:grid-cols-2">
            <Field label={ta("fullName")} value={profile.full_name} onChange={(e) => setProfile((p) => ({ ...p, full_name: e.target.value }))} />
            <Field label={to("destination.city")} value={profile.residence_city} onChange={(e) => setProfile((p) => ({ ...p, residence_city: e.target.value }))} />
            <Field
              label={to("funding.balance")}
              type="number"
              suffix={me?.profile.savings_currency ?? ""}
              value={profile.savings_balance}
              onChange={(e) => setProfile((p) => ({ ...p, savings_balance: e.target.value }))}
            />
            {me?.profile.segment === "nri" && (
              <Field
                label={to("work.days")}
                type="number"
                min={0}
                max={366}
                value={profile.india_days_this_fy}
                onChange={(e) => setProfile((p) => ({ ...p, india_days_this_fy: e.target.value }))}
              />
            )}
          </div>
          <Button className="mt-8" onClick={saveProfile}>
            {tc("save")}
          </Button>
        </Block>

        <Block title={t("notifications")} saved={saved === "notifications"} savedLabel={t("saved")}>
          {settings && (
            <>
              <div className="flex flex-wrap gap-2">
                <Toggle label={t("notifyObligations")} checked={settings.notify_obligations} onChange={(v) => void patchSettings({ notify_obligations: v })} />
                <Toggle label={t("notifyFx")} checked={settings.notify_fx} onChange={(v) => void patchSettings({ notify_fx: v })} />
                <Toggle label={t("notifyDocuments")} checked={settings.notify_documents} onChange={(v) => void patchSettings({ notify_documents: v })} />
              </div>
              <div className="mt-8 grid gap-8 sm:grid-cols-2">
                <Field
                  label={t("threshold")}
                  type="number"
                  step="0.25"
                  min={0.25}
                  suffix="%"
                  defaultValue={settings.fx_alert_threshold_pct}
                  onBlur={(e) => void patchSettings({ fx_alert_threshold_pct: e.target.value })}
                />
                <Field
                  label={t("leadDays")}
                  type="number"
                  min={1}
                  max={60}
                  defaultValue={settings.reminder_lead_days}
                  onBlur={(e) => void patchSettings({ reminder_lead_days: Number(e.target.value) })}
                />
              </div>
            </>
          )}
        </Block>

        <Block title={t("privacy")}>
          <p className="max-w-[44rem] text-[14px] leading-relaxed text-fg-muted">{t("privacyBody")}</p>
          <h3 className="mt-8 text-[12px] uppercase tracking-[0.16em] text-fg-faint">{t("consents")}</h3>
          {!consents?.length ? (
            <p className="mt-3 text-[13px] text-fg-faint">{t("noConsents")}</p>
          ) : (
            <ul className="mt-3 divide-y divide-line border-y border-line">
              {consents.map((c) => (
                <li key={c.id} className="num flex justify-between py-2.5 font-mono text-[12px] text-fg-muted">
                  <span>{c.kind} · {c.text_version}</span>
                  <span>{new Date(c.created_at).toLocaleString()}</span>
                </li>
              ))}
            </ul>
          )}
          <Button variant="outline" className="mt-8" onClick={exportData}>
            ↓ {t("export")}
          </Button>
        </Block>

        <Block title={t("deleteTitle")} danger>
          <p className="max-w-[44rem] text-[14px] leading-relaxed text-fg-muted">{t("deleteBody")}</p>
          <div className="mt-6 flex max-w-md flex-col gap-4 sm:flex-row sm:items-end">
            <Field label={t("deleteConfirm")} value={confirmText} onChange={(e) => setConfirmText(e.target.value)} className="flex-1" />
            <Button
              className="bg-negative text-ink-950 hover:bg-negative/80"
              disabled={confirmText !== "DELETE"}
              onClick={deleteAccount}
            >
              {t("delete")}
            </Button>
          </div>
        </Block>
      </div>
    </div>
  );
}

function Block({ title, children, saved, savedLabel, danger }: { title: string; children: React.ReactNode; saved?: boolean; savedLabel?: string; danger?: boolean }) {
  return (
    <section className="grid gap-6 px-5 py-10 md:px-10 lg:grid-cols-[260px_1fr]">
      <div>
        <h2 className={`font-serif text-[1.5rem] ${danger ? "text-negative" : ""}`}>{title}</h2>
        {saved && <p className="mt-1 text-[12px] text-positive">✓ {savedLabel}</p>}
      </div>
      <div>{children}</div>
    </section>
  );
}
