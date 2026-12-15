"use client";

import { useTranslations } from "next-intl";
import { Kicker, Reveal } from "./Reveal";

export function Trust() {
  const t = useTranslations("trust");
  const items = t.raw("items") as { title: string; body: string }[];
  return (
    <section id="trust" className="relative scroll-mt-20 border-t border-line py-[14vh]">
      <div className="mx-auto max-w-[1440px] px-4 md:px-10">
        <Reveal>
          <Kicker>{t("kicker")}</Kicker>
          <h2 className="max-w-[16ch] font-serif text-[clamp(2.2rem,4.6vw,4rem)] leading-[1.02]">{t("title")}</h2>
        </Reveal>
        <ol className="mt-16 grid gap-x-10 border-t border-line md:grid-cols-2 xl:grid-cols-4">
          {items.map((item, i) => (
            <Reveal key={item.title} delay={i * 0.08} className="border-b border-line py-8 xl:border-b-0 xl:pr-6">
              <li>
                <span className="num font-mono text-[11px] text-fg-faint">{String(i + 1).padStart(2, "0")}</span>
                <h3 className="mt-6 font-serif text-[1.65rem] leading-tight">
                  <span className="text-fg-faint line-through decoration-negative/70 decoration-1">{item.title}</span>
                </h3>
                <p className="mt-4 text-[14px] leading-relaxed text-fg-muted">{item.body}</p>
              </li>
            </Reveal>
          ))}
        </ol>
      </div>
    </section>
  );
}
