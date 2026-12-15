"use client";

import { LayoutGroup, motion } from "motion/react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Wordmark } from "@/components/brand/Wordmark";
import { LocaleSwitch } from "@/components/landing/LocaleSwitch";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { cn } from "@/lib/cn";
import { supabaseBrowser } from "@/lib/supabase/client";
import { Icons } from "./icons";
import { useWorkspace } from "./workspace";

const NAV = [
  { href: "/app", key: "today", icon: Icons.today },
  { href: "/app/planner", key: "planner", icon: Icons.planner },
  { href: "/app/documents", key: "documents", icon: Icons.documents },
  { href: "/app/forex", key: "forex", icon: Icons.forex },
  { href: "/app/payments", key: "payments", icon: Icons.payments },
  { href: "/app/inbox", key: "inbox", icon: Icons.inbox },
  { href: "/app/settings", key: "settings", icon: Icons.settings },
] as const;

const MOBILE = new Set(["today", "planner", "documents", "payments", "inbox"]);

export function AppShell({ children }: { children: ReactNode }) {
  const t = useTranslations("app");
  const pathname = usePathname();
  const router = useRouter();
  const { me } = useWorkspace();
  const active = (href: string) => (href === "/app" ? pathname === "/app" : pathname.startsWith(href));

  async function signOut() {
    await supabaseBrowser().auth.signOut();
    router.replace("/");
    router.refresh();
  }

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[232px_1fr]">
      <aside className="sticky top-0 hidden h-dvh flex-col border-r border-line px-4 py-6 lg:flex">
        <Link href="/app" className="px-2">
          <Wordmark size="sm" />
        </Link>
        <LayoutGroup id="rail">
          <nav className="mt-10 flex flex-col gap-0.5" aria-label="Workspace">
            {NAV.map(({ href, key, icon: Icon }) => (
              <Link
                key={key}
                href={href}
                className={cn(
                  "relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-[14px] transition-colors",
                  active(href) ? "text-fg" : "text-fg-faint hover:text-fg-muted",
                )}
                aria-current={active(href) ? "page" : undefined}
              >
                {active(href) && (
                  <motion.span
                    layoutId="rail-active"
                    className="absolute inset-0 rounded-lg bg-white/[0.05]"
                    transition={{ type: "spring", stiffness: 420, damping: 36 }}
                  />
                )}
                {active(href) && (
                  <motion.span layoutId="rail-bar" className="absolute -left-4 top-2 bottom-2 w-0.5 rounded-full bg-blue" />
                )}
                <Icon className="relative size-[18px]" />
                <span className="relative">{t(`nav.${key}`)}</span>
              </Link>
            ))}
          </nav>
        </LayoutGroup>
        <div className="mt-auto space-y-4 px-2">
          <p className="flex items-center gap-2 text-[11px] text-warning/90">
            <span className="size-1.5 rounded-full bg-warning" /> {t("simBanner")}
          </p>
          <div className="flex items-center justify-between">
            <LocaleSwitch />
            <button type="button" onClick={signOut} className="text-fg-faint transition-colors hover:text-fg" title={t("nav.signOut")}>
              <Icons.out className="size-[18px]" />
              <span className="sr-only">{t("nav.signOut")}</span>
            </button>
          </div>
          {me && (
            <div className="border-t border-line pt-4">
              <p className="truncate text-[13px] text-fg">{me.profile.full_name ?? me.profile.email}</p>
              <p className="truncate text-[11px] text-fg-faint">
                {me.profile.segment === "nri" ? "NRI" : "Student"} · {me.profile.residence_city}
              </p>
            </div>
          )}
        </div>
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-line bg-ink-950/85 px-4 backdrop-blur-xl lg:hidden">
        <Wordmark size="sm" />
        <div className="flex items-center gap-2">
          <span className="size-1.5 rounded-full bg-warning" title={t("simBanner")} />
          <LocaleSwitch />
          <Link href="/app/settings" className="p-1.5 text-fg-faint" aria-label={t("nav.settings")}>
            <Icons.settings className="size-[18px]" />
          </Link>
        </div>
      </header>

      <div className="min-w-0 pb-24 lg:pb-0">{children}</div>

      {/* Mobile tab bar */}
      <nav
        className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-line bg-ink-950/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl lg:hidden"
        aria-label="Workspace"
      >
        {NAV.filter((n) => MOBILE.has(n.key)).map(({ href, key, icon: Icon }) => (
          <Link
            key={key}
            href={href}
            className={cn("flex flex-col items-center gap-1 py-2.5 text-[10px]", active(href) ? "text-blue" : "text-fg-faint")}
          >
            <Icon className="size-5" />
            {t(`nav.${key}`)}
          </Link>
        ))}
      </nav>
    </div>
  );
}

export function PageHeader({ kicker, title, body, actions }: { kicker?: string; title: ReactNode; body?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="flex flex-col gap-6 border-b border-line px-5 pb-8 pt-8 md:flex-row md:items-end md:justify-between md:px-10 md:pt-12">
      <div className="max-w-[46rem]">
        {kicker && <p className="mb-3 text-[11px] uppercase tracking-[0.22em] text-blue">{kicker}</p>}
        <h1 className="font-serif text-[clamp(2rem,3.6vw,3.25rem)] leading-[1.04]">{title}</h1>
        {body && <div className="mt-3 text-[15px] leading-relaxed text-fg-muted">{body}</div>}
      </div>
      {actions && <div className="flex shrink-0 gap-2">{actions}</div>}
    </header>
  );
}
