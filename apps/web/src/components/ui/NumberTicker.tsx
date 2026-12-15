"use client";

import { animate, useMotionValue, useMotionValueEvent } from "motion/react";
import { useEffect, useState } from "react";
import { useReducedMotion } from "@/hooks/use-media";

/** Animates between computed values so users see that a number changed, and by how much. */
export function NumberTicker({ value, format }: { value: number; format: (n: number) => string }) {
  const mv = useMotionValue(value);
  const [display, setDisplay] = useState(() => format(value));
  const reduced = useReducedMotion();
  useMotionValueEvent(mv, "change", (v) => setDisplay(format(v)));
  useEffect(() => {
    if (reduced) {
      mv.set(value);
      return;
    }
    const controls = animate(mv, value, { duration: 0.8, ease: [0.16, 1, 0.3, 1] });
    return () => controls.stop();
  }, [value, mv, reduced]);
  return <span className="num">{display}</span>;
}
