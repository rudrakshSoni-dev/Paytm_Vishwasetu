"use client";

import { motion, useMotionValueEvent, useScroll } from "motion/react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Wordmark } from "@/components/brand/Wordmark";
import { buttonClass } from "@/components/ui/Button";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/cn";
import { LocaleSwitch } from "./LocaleSwitch";

const SECTIONS = [
  { id: "journeys", key: "students" },
  { id: "intelligence", key: "intelligence" },
  { id: "forex", key: "forex" },
  { id: "trust", key: "trust" },
] as const;

export function SiteNav() {
  const t = useTranslations("nav");
  const { scrollY } = useScroll();
  const [scrolled, setScrolled] = useState(false);
  useMotionValueEvent(scrollY, "change", (y) => setScrolled(y > 24));

  return (
    <motion.header
      initial={{ y: -24, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1], delay: 0.2 }}
      className={cn(
        "fixed inset-x-0 top-0 z-50 transition-[background,border-color] duration-500",
        scrolled ? "border-b border-line bg-ink-950/75 backdrop-blur-xl" : "border-b border-transparent",
      )}
    >
      <nav className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-4 md:px-10">
        <Link href="/" className="shrink-0" aria-label="Paytm VishwaSetu home">
          <Wordmark size="sm" className="md:text-[17px]" />
        </Link>
        <ul className="hidden items-center gap-8 text-[13px] text-fg-muted lg:flex">
          {SECTIONS.map((s) => (
            <li key={s.id}>
              <a href={`#${s.id}`} className="transition-colors hover:text-fg">
                {t(s.key)}
              </a>
            </li>
          ))}
        </ul>
        <div className="flex items-center gap-2 md:gap-3">
          <LocaleSwitch className="hidden sm:flex" />
          <span className="hidden sm:inline">
            <Link href="/sign-in" className={buttonClass("ghost", "sm")}>
              {t("signIn")}
            </Link>
          </span>
          <Link href="/sign-up" className={buttonClass("primary", "sm")}>
            {t("begin")}
          </Link>
        </div>
      </nav>
    </motion.header>
  );
}
