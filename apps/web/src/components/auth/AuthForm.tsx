"use client";

import { AnimatePresence, motion } from "motion/react";
import { useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Link, useRouter } from "@/i18n/navigation";
import { cn } from "@/lib/cn";
import { supabaseBrowser } from "@/lib/supabase/client";

type Mode = "sign-in" | "sign-up";
type Segment = "student" | "nri";

export function AuthForm({ mode }: { mode: Mode }) {
  const t = useTranslations("auth");
  const router = useRouter();
  const params = useSearchParams();
  const [segment, setSegment] = useState<Segment>(params.get("segment") === "nri" ? "nri" : "student");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const next = params.get("next");
  const corridor = params.get("corridor");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (mode === "sign-up" && !consent) return setError(t("errors.consent"));
    setBusy(true);
    const supabase = supabaseBrowser();
    try {
      if (mode === "sign-up") {
        const { data, error } = await supabase.auth.signUp({
          email,
          password,
          options: {
            data: { full_name: name, segment },
            emailRedirectTo: `${window.location.origin}/auth/callback?next=/onboarding`,
          },
        });
        if (error) throw error;
        if (!data.session) {
          setNotice(t("magicSent", { email }));
          return;
        }
        const query: Record<string, string> = { segment };
        if (corridor) query.corridor = corridor;
        router.push({ pathname: "/onboarding", query });
      } else {
        const { error } = await supabase.auth.signInWithPassword({ email, password });
        if (error) throw Object.assign(error, { invalid: true });
        router.push(next?.replace(/^\/(en|hi)/, "") || "/app");
      }
      router.refresh();
    } catch (err) {
      const e = err as { invalid?: boolean; message?: string };
      setError(e.invalid ? t("errors.invalid") : (e.message ?? t("errors.generic")));
    } finally {
      setBusy(false);
    }
  }

  async function onMagicLink() {
    if (!email) return setError(t("email"));
    setBusy(true);
    setError(null);
    const { error } = await supabaseBrowser().auth.signInWithOtp({
      email,
      options: { emailRedirectTo: `${window.location.origin}/auth/callback?next=/app`, shouldCreateUser: false },
    });
    setBusy(false);
    if (error) setError(error.message);
    else setNotice(t("magicSent", { email }));
  }

  return (
    <div>
      <motion.h1
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
        className="font-serif text-[2.75rem] leading-[1.02]"
      >
        {mode === "sign-in" ? t("signInTitle") : t("signUpTitle")}
      </motion.h1>
      <p className="mt-3 text-[15px] text-fg-muted">{mode === "sign-in" ? t("signInBody") : t("signUpBody")}</p>

      <AnimatePresence mode="wait">
        {notice ? (
          <motion.p
            key="notice"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-10 rounded-xl border border-blue/30 bg-blue/[0.06] p-4 text-[14px] text-fg"
            role="status"
          >
            {notice}
          </motion.p>
        ) : (
          <motion.form key="form" onSubmit={onSubmit} className="mt-10 space-y-6" noValidate>
            {mode === "sign-up" && (
              <>
                <fieldset>
                  <legend className="text-[12px] text-fg-faint">{t("iAm")}</legend>
                  <div className="mt-2 grid grid-cols-2 gap-2" role="radiogroup">
                    {(["student", "nri"] as const).map((s) => (
                      <button
                        key={s}
                        type="button"
                        role="radio"
                        aria-checked={segment === s}
                        onClick={() => setSegment(s)}
                        className={cn(
                          "rounded-xl border px-4 py-3 text-left text-[14px] transition-colors duration-300",
                          segment === s ? "border-blue bg-blue/10 text-fg" : "border-line text-fg-muted hover:border-line-strong",
                        )}
                      >
                        {s === "student" ? t("segmentStudent") : t("segmentNri")}
                      </button>
                    ))}
                  </div>
                </fieldset>
                <Field label={t("fullName")} value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" required />
              </>
            )}
            <Field
              label={t("email")}
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              required
            />
            <Field
              label={t("password")}
              type="password"
              hint={mode === "sign-up" ? t("passwordHint") : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete={mode === "sign-up" ? "new-password" : "current-password"}
              minLength={8}
              required
            />
            {mode === "sign-up" && (
              <label className="flex cursor-pointer items-start gap-3 text-[13px] leading-relaxed text-fg-muted">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="mt-1 size-4 shrink-0 accent-[#00baf2]"
                />
                {t("consent")}
              </label>
            )}
            {error && (
              <p className="text-[13px] text-negative" role="alert">
                {error}
              </p>
            )}
            <Button type="submit" size="lg" className="w-full" disabled={busy}>
              {busy ? "…" : mode === "sign-in" ? t("signIn") : t("signUp")}
            </Button>
            {mode === "sign-in" && (
              <>
                <div className="flex items-center gap-3 text-[11px] uppercase tracking-[0.16em] text-fg-faint">
                  <span className="h-px flex-1 bg-line" />
                  {t("or")}
                  <span className="h-px flex-1 bg-line" />
                </div>
                <Button type="button" variant="outline" size="lg" className="w-full" onClick={onMagicLink} disabled={busy}>
                  {t("magicLink")}
                </Button>
              </>
            )}
          </motion.form>
        )}
      </AnimatePresence>

      <p className="mt-10 text-[13px] text-fg-faint">
        {mode === "sign-in" ? t("noAccount") : t("haveAccount")}{" "}
        <Link href={mode === "sign-in" ? "/sign-up" : "/sign-in"} className="text-blue hover:text-blue-soft">
          {mode === "sign-in" ? t("createOne") : t("signInInstead")}
        </Link>
      </p>
    </div>
  );
}
