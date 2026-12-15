"use client";

import { motion } from "motion/react";
import { useTranslations } from "next-intl";
import { globeActions } from "@/components/globe/globe-store";
import { buttonClass } from "@/components/ui/Button";
import { Link } from "@/i18n/navigation";
import { useChapter } from "./use-chapter";

const rise = (delay: number) => ({
  initial: { opacity: 0, y: 28, filter: "blur(8px)" },
  animate: { opacity: 1, y: 0, filter: "blur(0px)" },
  transition: { duration: 1.1, ease: [0.16, 1, 0.3, 1] as const, delay },
});

export function Hero() {
  const t = useTranslations("hero");
  const ref = useChapter<HTMLElement>(() => globeActions.focusIndia());

  return (
    <section ref={ref} className="relative flex flex-col justify-end pb-14 md:min-h-[100svh] md:justify-center md:pb-0 md:pt-16">
      <motion.p {...rise(0.35)} className="mb-6 flex items-center gap-3 text-[12px] uppercase tracking-[0.22em] text-blue">
        <span className="h-px w-8 bg-blue/60" aria-hidden />
        {t("eyebrow")}
      </motion.p>
      <h1 className="font-serif text-[clamp(2.9rem,5.8vw,6.75rem)] leading-[0.92] tracking-[-0.02em] text-fg">
        <motion.span {...rise(0.45)} className="block">
          {t("titleA")}
        </motion.span>
        <motion.span {...rise(0.6)} className="block">
          <em className="text-blue-soft">{t("titleB")}</em>
        </motion.span>
        <motion.span {...rise(0.72)} className="block">
          {t("titleC")}
        </motion.span>
      </h1>
      <motion.p {...rise(0.9)} className="mt-8 max-w-[34rem] text-[15px] leading-relaxed text-fg-muted md:text-base">
        {t("body")}
      </motion.p>
      <motion.div {...rise(1.05)} className="mt-10 flex flex-wrap gap-3">
        <Link href={{ pathname: "/sign-up", query: { segment: "student" } }} className={buttonClass("primary", "lg")}>
          {t("ctaStudent")}
          <Arrow />
        </Link>
        <Link href={{ pathname: "/sign-up", query: { segment: "nri" } }} className={buttonClass("outline", "lg")}>
          {t("ctaNri")}
        </Link>
      </motion.div>
      <motion.p
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 1.8, duration: 1 }}
        className="mt-14 hidden items-center gap-3 text-[12px] text-fg-faint md:flex"
      >
        <span className="relative flex size-2">
          <span className="absolute inset-0 animate-pulse-ring rounded-full bg-blue" />
          <span className="relative size-2 rounded-full bg-blue" />
        </span>
        {t("explore")}
      </motion.p>
    </section>
  );
}

export function Arrow({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" className={className ?? "size-4"} fill="none" aria-hidden>
      <path d="M3 8h10m0 0L9 4m4 4-4 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
