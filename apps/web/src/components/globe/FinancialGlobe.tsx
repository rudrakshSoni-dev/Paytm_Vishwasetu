"use client";

import { Canvas } from "@react-three/fiber";
import { useLocale } from "next-intl";
import { Suspense, useCallback, useRef } from "react";
import { useIsDesktop, useReducedMotion } from "@/hooks/use-media";
import { CORRIDORS } from "@/lib/corridors";
import { cn } from "@/lib/cn";
import { globeActions, useGlobe } from "./globe-store";
import { GlobeScene, type GlobeFlow } from "./GlobeScene";

export type { GlobeFlow };

// Cities whose labels would collide with a neighbour (London/Frankfurt) sit on the left.
const LEFT_LABELS = new Set(["london", "toronto"]);

type Props = {
  flows: GlobeFlow[];
  className?: string;
  /** Show clickable city labels in the DOM layer. */
  labels?: boolean;
  interactive?: boolean;
  /** Optional secondary text per city (e.g. a rate or a due amount). */
  annotations?: Record<string, string>;
};

/**
 * The financial globe: corridors from India to each destination, encoded with data.
 * One component powers both the landing story and the workspace corridor view.
 */
export function FinancialGlobe({ flows, className, labels = true, interactive = true, annotations }: Props) {
  const reducedMotion = useReducedMotion();
  const desktop = useIsDesktop();
  const labelRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const locale = useLocale();
  const selected = useGlobe((s) => s.selectedCity);

  const onPositions = useCallback((pos: Record<string, { x: number; y: number; visible: boolean }>) => {
    for (const [id, p] of Object.entries(pos)) {
      const el = labelRefs.current[id];
      if (!el) continue;
      el.style.transform = `translate3d(${p.x}px, ${p.y}px, 0)`;
      el.style.opacity = p.visible ? "1" : "0";
      el.style.pointerEvents = p.visible ? "auto" : "none";
      el.tabIndex = p.visible ? 0 : -1;
    }
  }, []);

  return (
    <div className={cn("select-none", className ?? "relative")}>
      <Canvas
        dpr={[1, desktop ? 1.75 : 1.5]}
        camera={{ position: [0, 0, desktop ? 4.6 : 4.4], fov: 35, near: 0.1, far: 50 }}
        gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
        frameloop={reducedMotion ? "demand" : "always"}
        onPointerMissed={() => globeActions.select(null)}
        className="!touch-pan-y"
        aria-hidden
      >
        <Suspense fallback={null}>
          <GlobeScene
            flows={flows}
            dense={desktop}
            reducedMotion={reducedMotion}
            interactive={interactive}
            onCityScreenPosition={labels ? onPositions : undefined}
          />
        </Suspense>
      </Canvas>

      {labels && (
        <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-label="Corridors">
          {CORRIDORS.map((c) => {
            const active = selected === c.hub.id;
            return (
              <button
                key={c.hub.id}
                ref={(el) => {
                  labelRefs.current[c.hub.id] = el;
                }}
                type="button"
                onClick={() => globeActions.select(active ? null : c.hub.id)}
                onMouseEnter={() => globeActions.hover(c.hub.id)}
                onMouseLeave={() => globeActions.hover(null)}
                className="group absolute left-0 top-0 opacity-0 transition-opacity duration-300 will-change-transform"
                aria-pressed={active}
                aria-label={`${c.hub.name} · ${c.currency}`}
              >
                <span
                  className={cn(
                    LEFT_LABELS.has(c.hub.id) ? "-ml-3 -translate-x-full flex-row-reverse" : "ml-3",
                    "-mt-3 flex items-baseline gap-2 whitespace-nowrap rounded-full px-2.5 py-1 text-[11px] tracking-wide transition-colors duration-300",
                    active ? "bg-blue text-ink-950" : "text-fg/80 group-hover:text-fg",
                  )}
                >
                  <span className="font-medium">{locale === "hi" ? c.hub.nameHi : c.hub.name}</span>
                  <span className={cn("num font-mono text-[10px]", active ? "text-ink-950/70" : "text-fg-faint")}>
                    {annotations?.[c.hub.id] ?? c.currency}
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
