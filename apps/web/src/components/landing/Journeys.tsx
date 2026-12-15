"use client";

import { useTranslations } from "next-intl";
import { globeActions } from "@/components/globe/globe-store";
import { Kicker, Reveal } from "./Reveal";
import { useChapter } from "./use-chapter";

export function Journeys() {
  const t = useTranslations("journeys");
  const intro = useChapter<HTMLDivElement>(() => globeActions.focusCity("london"));
  const student = useChapter<HTMLDivElement>(() => globeActions.focusCity("london"));
  const nri = useChapter<HTMLDivElement>(() => globeActions.focusCity("dubai"));

  return (
    <section id="journeys" className="relative scroll-mt-20 py-[12vh]">
      <div ref={intro}>
        <Reveal>
          <Kicker>{t("kicker")}</Kicker>
          <h2 className="max-w-[18ch] font-serif text-[clamp(2.2rem,4.6vw,4rem)] leading-[1.02] tracking-[-0.01em]">
            {t("title")}
          </h2>
        </Reveal>
      </div>

      <div ref={student} className="mt-[18vh]">
        <Persona
          tag={t("studentTag")}
          name={t("studentName")}
          body={t("studentBody")}
          points={t.raw("studentPoints") as string[]}
          route="Delhi → London · GBP"
        />
      </div>
      <div ref={nri} className="mt-[22vh]">
        <Persona
          tag={t("nriTag")}
          name={t("nriName")}
          body={t("nriBody")}
          points={t.raw("nriPoints") as string[]}
          route="Dubai → Mumbai · AED"
        />
      </div>
    </section>
  );
}

function Persona({ tag, name, body, points, route }: { tag: string; name: string; body: string; points: string[]; route: string }) {
  return (
    <Reveal className="max-w-[34rem] rounded-2xl bg-ink-950/80 p-1 backdrop-blur-sm md:bg-transparent md:p-0 md:backdrop-blur-none">
      <div className="flex items-baseline justify-between gap-6 border-b border-line pb-4">
        <span className="text-[11px] uppercase tracking-[0.2em] text-fg-faint">{tag}</span>
        <span className="num font-mono text-[11px] text-blue">{route}</span>
      </div>
      <h3 className="mt-6 font-serif text-[clamp(1.6rem,2.6vw,2.3rem)] leading-tight">{name}</h3>
      <p className="mt-4 text-[15px] leading-relaxed text-fg-muted">{body}</p>
      <ul className="mt-8 divide-y divide-line border-y border-line">
        {points.map((p, i) => (
          <li key={p} className="flex items-center gap-5 py-3.5 text-[14px]">
            <span className="num w-6 font-mono text-[11px] text-fg-faint">{String(i + 1).padStart(2, "0")}</span>
            <span className="text-fg/90">{p}</span>
          </li>
        ))}
      </ul>
    </Reveal>
  );
}
