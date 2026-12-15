"use client";

import { AnimatePresence, motion, useInView } from "motion/react";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";
import { globeActions } from "@/components/globe/globe-store";
import { useReducedMotion } from "@/hooks/use-media";
import { cn } from "@/lib/cn";
import { Kicker, Reveal } from "./Reveal";
import { useChapter } from "./use-chapter";

type AgentKey = "orchestrator" | "profile" | "document" | "planning" | "forex" | "compliance" | "action";

// Positions on a 100×100 grid: orchestrator in the middle, specialists around it, action last.
const NODES: { key: AgentKey; x: number; y: number }[] = [
  { key: "orchestrator", x: 50, y: 14 },
  { key: "profile", x: 12, y: 46 },
  { key: "document", x: 37, y: 46 },
  { key: "planning", x: 63, y: 46 },
  { key: "forex", x: 88, y: 46 },
  { key: "compliance", x: 30, y: 82 },
  { key: "action", x: 70, y: 82 },
];
// Execution order of the illustrative run (document isn't needed for this question).
const SEQUENCE: AgentKey[] = ["orchestrator", "profile", "planning", "forex", "compliance", "action"];

export function AgentGraph() {
  const t = useTranslations("intelligence");
  const chapter = useChapter<HTMLElement>(() => globeActions.release());
  const graphRef = useRef<HTMLDivElement>(null);
  const inView = useInView(graphRef, { amount: 0.5 });
  const reduced = useReducedMotion();
  const [tick, setStep] = useState(-1);

  useEffect(() => {
    if (!inView || reduced) return;
    const id = setInterval(() => setStep((s) => (s >= SEQUENCE.length + 2 ? 0 : s + 1)), 1100);
    return () => clearInterval(id);
  }, [inView, reduced]);
  // Reduced motion shows the finished run instead of animating it.
  const step = reduced && inView ? SEQUENCE.length - 1 : tick;

  const done = new Set(SEQUENCE.slice(0, Math.max(0, step + 1)));
  const current = SEQUENCE[Math.min(step, SEQUENCE.length - 1)];

  return (
    <section id="intelligence" ref={chapter} className="relative scroll-mt-20 py-[14vh]">
      <Reveal>
        <Kicker>{t("kicker")}</Kicker>
        <h2 className="max-w-[16ch] font-serif text-[clamp(2.2rem,4.6vw,4rem)] leading-[1.02]">{t("title")}</h2>
        <p className="mt-6 max-w-[34rem] text-[15px] leading-relaxed text-fg-muted">{t("body")}</p>
      </Reveal>

      <Reveal delay={0.1} className="mt-12 max-w-[40rem] rounded-2xl bg-ink-950/85 backdrop-blur-sm md:bg-transparent md:backdrop-blur-none">
        <div className="flex items-start gap-3 border-y border-line py-4">
          <span className="mt-0.5 rounded-full bg-blue/15 px-2 py-0.5 text-[10px] uppercase tracking-[0.16em] text-blue">Ask</span>
          <p className="font-serif text-xl italic leading-snug text-fg">“{t("query")}”</p>
        </div>

        <div ref={graphRef} className="relative mt-6 aspect-[10/7] w-full">
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full" aria-hidden>
            {NODES.filter((n) => n.key !== "orchestrator").map((n) => {
              const from = n.key === "action" || n.key === "compliance" ? NODES.find((m) => m.key === "planning")! : NODES[0];
              const lit = done.has(n.key);
              return (
                <motion.line
                  key={n.key}
                  x1={from.x}
                  y1={from.y}
                  x2={n.x}
                  y2={n.y}
                  stroke={lit ? "#00baf2" : "rgb(148 170 220 / 0.16)"}
                  strokeWidth={lit ? 0.5 : 0.3}
                  vectorEffect="non-scaling-stroke"
                  initial={false}
                  animate={{ pathLength: lit ? 1 : 1, opacity: lit ? 1 : 0.6 }}
                  transition={{ duration: 0.6 }}
                  style={{ strokeWidth: lit ? 1.4 : 1 }}
                />
              );
            })}
          </svg>
          {NODES.map((n) => {
            const lit = done.has(n.key);
            const active = current === n.key && step < SEQUENCE.length;
            return (
              <div
                key={n.key}
                className="absolute -translate-x-1/2 -translate-y-1/2"
                style={{ left: `${n.x}%`, top: `${n.y}%` }}
              >
                <div
                  className={cn(
                    "relative whitespace-nowrap rounded-full border px-3 py-1.5 text-[11px] font-medium transition-all duration-500 md:text-[12px]",
                    lit ? "border-blue/70 bg-blue/[0.12] text-fg" : "border-line-strong bg-ink-900 text-fg-faint",
                    active && "shadow-[0_0_32px_-4px_rgba(0,186,242,0.7)]",
                    n.key === "document" && "border-dashed",
                  )}
                >
                  {t(`agents.${n.key}`)}
                </div>
              </div>
            );
          })}
        </div>

        <div className="mt-4 min-h-[3.5rem] border-t border-line pt-4">
          <AnimatePresence mode="wait">
            {step >= 0 && (
              <motion.p
                key={current}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.35 }}
                className="flex items-baseline gap-3 text-[13px]"
              >
                <span className="num font-mono text-[11px] text-blue">{t(`agents.${current}`)}</span>
                <span className="text-fg-muted">{t(`agentNotes.${current}`)}</span>
              </motion.p>
            )}
          </AnimatePresence>
          <p className="mt-2 text-[10px] uppercase tracking-[0.16em] text-fg-faint">Illustrative run</p>
        </div>

        <ul className="mt-8 grid grid-cols-2 gap-x-6 gap-y-3 text-[13px] text-fg/85">
          {(t.raw("guarantees") as string[]).map((g) => (
            <li key={g} className="flex items-center gap-2.5">
              <Check />
              {g}
            </li>
          ))}
        </ul>
      </Reveal>
    </section>
  );
}

function Check() {
  return (
    <svg viewBox="0 0 16 16" className="size-3.5 shrink-0 text-blue" fill="none" aria-hidden>
      <path d="m3.5 8.5 3 3 6-7" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
