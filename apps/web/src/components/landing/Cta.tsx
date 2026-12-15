"use client";

import { motion } from "motion/react";
import { useTranslations } from "next-intl";
import { Wordmark } from "@/components/brand/Wordmark";
import { Link } from "@/i18n/navigation";
import { Arrow } from "./Hero";
import { Reveal } from "./Reveal";

export function Cta() {
  const t = useTranslations("cta");
  const doors = [
    { segment: "student", title: t("student"), body: t("studentBody"), route: "IN → GB · US · CA · AU · DE" },
    { segment: "nri", title: t("nri"), body: t("nriBody"), route: "AE · US · GB · CA · AU → IN" },
  ];
  return (
    <section className="relative overflow-hidden border-t border-line py-[14vh]">
      <div
        className="pointer-events-none absolute inset-x-0 bottom-0 h-[60%] bg-[radial-gradient(60%_80%_at_50%_100%,rgba(0,46,110,0.55),transparent)]"
        aria-hidden
      />
      <div className="relative mx-auto max-w-[1440px] px-4 md:px-10">
        <Reveal>
          <h2 className="max-w-[18ch] font-serif text-[clamp(2.2rem,5vw,4.5rem)] leading-[1.02]">{t("title")}</h2>
        </Reveal>
        <div className="mt-14 grid gap-px overflow-hidden rounded-2xl border border-line bg-line md:grid-cols-2">
          {doors.map((d, i) => (
            <Reveal key={d.segment} delay={i * 0.08}>
              <Link
                href={{ pathname: "/sign-up", query: { segment: d.segment } }}
                className="group flex h-full flex-col justify-between bg-ink-950 p-8 transition-colors duration-500 hover:bg-navy-900 md:p-12"
              >
                <span className="num font-mono text-[11px] tracking-wide text-blue">{d.route}</span>
                <span className="mt-16 block">
                  <span className="flex items-center justify-between gap-6">
                    <span className="font-serif text-[clamp(2rem,3.6vw,3rem)] leading-none">{d.title}</span>
                    <motion.span className="flex size-12 shrink-0 items-center justify-center rounded-full border border-line-strong transition-colors duration-300 group-hover:border-blue group-hover:bg-blue group-hover:text-ink-950">
                      <Arrow className="size-5 transition-transform duration-300 group-hover:translate-x-0.5" />
                    </motion.span>
                  </span>
                  <span className="mt-4 block max-w-[30rem] text-[15px] text-fg-muted">{d.body}</span>
                </span>
              </Link>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Footer() {
  const t = useTranslations("footer");
  const tb = useTranslations("brand");
  return (
    <footer className="border-t border-line">
      <div className="mx-auto max-w-[1440px] px-4 pb-10 pt-16 md:px-10">
        <Wordmark size="xl" className="text-fg/90" />
        <div className="mt-12 grid gap-8 border-t border-line pt-8 text-[12px] text-fg-faint md:grid-cols-[1fr_2fr]">
          <div className="space-y-1">
            <p className="text-fg-muted">{tb("tagline")}</p>
            <p>{tb("team")}</p>
            <p>{t("rights")}</p>
          </div>
          <p className="max-w-[60rem] leading-relaxed">{t("disclaimer")}</p>
        </div>
      </div>
    </footer>
  );
}
