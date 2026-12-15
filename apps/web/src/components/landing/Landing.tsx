"use client";

import dynamic from "next/dynamic";
import { useMemo } from "react";
import type { GlobeFlow } from "@/components/globe/FinancialGlobe";
import { useApi } from "@/hooks/use-api";
import { useIsDesktop } from "@/hooks/use-media";
import type { CorridorsResponse } from "@/lib/api/types";
import { CORRIDORS } from "@/lib/corridors";
import { formatRate } from "@/lib/format";
import { AgentGraph } from "./AgentGraph";
import { CorridorPanel } from "./CorridorPanel";
import { Cta, Footer } from "./Cta";
import { ForexSimulator } from "./ForexSimulator";
import { Hero } from "./Hero";
import { Journeys } from "./Journeys";
import { SiteNav } from "./SiteNav";
import { Trust } from "./Trust";

const FinancialGlobe = dynamic(() => import("@/components/globe/FinancialGlobe").then((m) => m.FinancialGlobe), {
  ssr: false,
  loading: () => <GlobePlaceholder />,
});

// Students mostly send money out of India; Gulf NRIs mostly send it home.
const DIRECTION: Record<string, GlobeFlow["direction"]> = {
  GBP: "out",
  USD: "both",
  CAD: "out",
  AUD: "out",
  EUR: "out",
  AED: "in",
};

export function Landing() {
  const desktop = useIsDesktop();
  const { data } = useApi<CorridorsResponse>("/fx/corridors", { auth: false });

  // Arc intensity encodes how much each corridor's simulated rate moved in 30 days.
  const { flows, annotations } = useMemo(() => {
    const moves = CORRIDORS.map((c) => {
      const live = data?.corridors.find((k) => k.currency === c.currency);
      return { c, move: live ? Math.abs(Number(live.change_30d_pct)) : 0.5, live };
    });
    const max = Math.max(...moves.map((m) => m.move), 0.01);
    return {
      flows: moves.map(({ c, move }) => ({
        cityId: c.hub.id,
        intensity: 0.25 + 0.75 * (move / max),
        direction: DIRECTION[c.currency],
      })),
      annotations: Object.fromEntries(
        moves.filter((m) => m.live).map(({ c, live }) => [c.hub.id, `₹${formatRate(live!.rate)}`]),
      ),
    };
  }, [data]);

  return (
    <>
      <SiteNav />
      <main id="top" className="relative overflow-x-clip">
        <div
          className="pointer-events-none absolute inset-x-0 top-0 h-[120vh] bg-[radial-gradient(70%_60%_at_75%_35%,rgba(0,46,110,0.38),transparent_70%)]"
          aria-hidden
        />
        <div className="relative mx-auto max-w-[1440px] px-4 md:px-10">
          {!desktop && (
            <div className="relative -mx-4 -mb-[18svh] mt-14 h-[52svh] [mask-image:linear-gradient(to_bottom,black_62%,transparent)]">
              <FinancialGlobe flows={flows} annotations={annotations} className="relative size-full" />
            </div>
          )}
          <div className="md:grid md:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] md:gap-6">
            <div className="relative z-10">
              <Hero />
              <Journeys />
              <AgentGraph />
              <ForexSimulator />
            </div>
            {desktop && (
              <div className="relative">
                <div className="sticky top-0 h-dvh">
                  <FinancialGlobe
                    flows={flows}
                    annotations={annotations}
                    className="absolute inset-y-0 -left-[8%] -right-[12%] md:-right-[18%]"
                  />
                  <div className="absolute bottom-10 right-0 z-20">
                    <CorridorPanel />
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
        {!desktop && (
          <div className="fixed inset-x-0 bottom-4 z-40 flex justify-center px-4">
            <CorridorPanel />
          </div>
        )}
        <Trust />
        <Cta />
      </main>
      <Footer />
    </>
  );
}

function GlobePlaceholder() {
  return (
    <div className="flex size-full items-center justify-center">
      <div className="aspect-square w-[62%] rounded-full bg-[radial-gradient(circle_at_35%_35%,#0f1d44,#05070d_70%)] shadow-[0_0_120px_-20px_rgba(0,186,242,0.35)]" />
    </div>
  );
}
