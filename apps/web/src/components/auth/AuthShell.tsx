import type { ReactNode } from "react";
import { Wordmark } from "@/components/brand/Wordmark";
import { LocaleSwitch } from "@/components/landing/LocaleSwitch";
import { Link } from "@/i18n/navigation";

/** Split layout: an editorial panel with the corridor motif on the left, the form on the right. */
export function AuthShell({ children, quote }: { children: ReactNode; quote: string }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.05fr_1fr]">
      <aside className="relative hidden overflow-hidden border-r border-line bg-[radial-gradient(80%_70%_at_30%_70%,rgba(0,46,110,0.55),transparent)] lg:block">
        <CorridorMotif />
        <div className="relative flex h-full flex-col justify-between p-12">
          <Link href="/" aria-label="Paytm VishwaSetu home">
            <Wordmark size="md" />
          </Link>
          <p className="max-w-[18ch] font-serif text-[clamp(2.4rem,3.6vw,3.6rem)] leading-[1.04]">{quote}</p>
          <p className="num font-mono text-[11px] text-fg-faint">IN ⇄ GB · US · CA · AE · AU · DE</p>
        </div>
      </aside>
      <main className="flex flex-col px-5 py-6 sm:px-10">
        <div className="flex items-center justify-between">
          <Link href="/" className="lg:invisible" aria-label="Paytm VishwaSetu home">
            <Wordmark size="sm" />
          </Link>
          <LocaleSwitch />
        </div>
        <div className="mx-auto flex w-full max-w-[400px] flex-1 flex-col justify-center py-12">{children}</div>
      </main>
    </div>
  );
}

/** Static arcs radiating from India: the same visual language as the globe, without WebGL. */
function CorridorMotif() {
  const arcs = [
    "M260 520 C 200 300, 80 260, -20 240",
    "M260 520 C 260 280, 180 140, 120 40",
    "M260 520 C 380 330, 520 280, 640 260",
    "M260 520 C 330 420, 430 380, 520 360",
    "M260 520 C 420 560, 560 640, 680 720",
    "M260 520 C 160 600, 60 700, -40 780",
  ];
  return (
    <svg viewBox="0 0 600 800" className="absolute inset-0 size-full" preserveAspectRatio="xMidYMid slice" aria-hidden>
      {arcs.map((d, i) => (
        <path key={d} d={d} fill="none" stroke="#00baf2" strokeOpacity={0.12 + (i % 3) * 0.06} strokeWidth={1} />
      ))}
      <circle cx="260" cy="520" r="4" fill="#5fd3ff" />
      <circle cx="260" cy="520" r="18" fill="none" stroke="#00baf2" strokeOpacity={0.35} />
      <circle cx="260" cy="520" r="44" fill="none" stroke="#00baf2" strokeOpacity={0.12} />
    </svg>
  );
}
