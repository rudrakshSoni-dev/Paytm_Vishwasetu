"use client";

import { motion, useAnimationControls } from "motion/react";
import { useRef, useState } from "react";
import { cn } from "@/lib/cn";

/**
 * Deliberate confirmation: the action fires only after a sustained press (pointer or Space/Enter),
 * so consent can't be given by an accidental tap.
 */
export function HoldToConfirm({
  label,
  holdingLabel,
  onConfirm,
  disabled,
  duration = 1.4,
}: {
  label: string;
  holdingLabel: string;
  onConfirm: () => void;
  disabled?: boolean;
  duration?: number;
}) {
  const controls = useAnimationControls();
  const [holding, setHolding] = useState(false);
  const done = useRef(false);

  const start = () => {
    if (disabled || done.current) return;
    setHolding(true);
    controls
      .start({ scaleX: 1, transition: { duration, ease: "linear" } })
      .then(() => {
        if (!done.current) {
          done.current = true;
          onConfirm();
        }
      });
  };
  const stop = () => {
    if (done.current) return;
    setHolding(false);
    controls.stop();
    void controls.start({ scaleX: 0, transition: { duration: 0.25 } });
  };

  return (
    <button
      type="button"
      disabled={disabled}
      onPointerDown={start}
      onPointerUp={stop}
      onPointerLeave={stop}
      onKeyDown={(e) => {
        if ((e.key === " " || e.key === "Enter") && !e.repeat) {
          e.preventDefault();
          start();
        }
      }}
      onKeyUp={(e) => (e.key === " " || e.key === "Enter") && stop()}
      className={cn(
        "relative h-14 w-full overflow-hidden rounded-full border border-blue/60 text-[15px] font-medium text-fg transition-colors select-none disabled:opacity-40",
        holding && "border-blue",
      )}
    >
      <motion.span
        className="absolute inset-0 origin-left bg-blue"
        initial={{ scaleX: 0 }}
        animate={controls}
        aria-hidden
      />
      <span className={cn("relative transition-colors", holding && "text-ink-950")}>{holding ? holdingLabel : label}</span>
    </button>
  );
}
