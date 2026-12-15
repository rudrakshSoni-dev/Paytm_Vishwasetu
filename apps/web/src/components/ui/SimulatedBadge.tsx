import { cn } from "@/lib/cn";

export function SimulatedBadge({ label, className }: { label: string; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border border-warning/30 bg-warning/[0.08] px-2 py-0.5 text-[10px] font-medium uppercase tracking-[0.12em] text-warning",
        className,
      )}
    >
      <span className="size-1 rounded-full bg-warning" aria-hidden />
      {label}
    </span>
  );
}
