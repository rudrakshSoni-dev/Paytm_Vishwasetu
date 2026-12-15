import { cn } from "@/lib/cn";

/** Tri-script identity: paytm / विश्वसेतु / VishwaSetu */
export function Wordmark({ className, size = "md" }: { className?: string; size?: "sm" | "md" | "lg" | "xl" }) {
  const scale = {
    sm: "text-[15px] gap-2",
    md: "text-[17px] gap-2.5",
    lg: "text-2xl gap-3.5",
    xl: "text-[clamp(2.25rem,7vw,6.5rem)] gap-[0.35em]",
  }[size];
  return (
    <span className={cn("inline-flex items-center leading-none", scale, className)} aria-label="Paytm VishwaSetu">
      <span className="font-sans font-semibold tracking-[-0.04em]" aria-hidden>
        <span className="text-fg">pay</span>
        <span className="text-blue">tm</span>
      </span>
      <Divider />
      <span className="font-deva translate-y-[0.06em]" aria-hidden>
        विश्वसेतु
      </span>
      <Divider />
      <span className="font-serif italic tracking-[-0.01em]" aria-hidden>
        VishwaSetu
      </span>
    </span>
  );
}

function Divider() {
  return <span className="h-[0.9em] w-px rotate-[18deg] bg-fg-faint/70" aria-hidden />;
}
