"use client";

import { motion, type HTMLMotionProps } from "motion/react";
import { forwardRef } from "react";
import { cn } from "@/lib/cn";

type Variant = "primary" | "ghost" | "outline" | "quiet";

const styles: Record<Variant, string> = {
  primary: "bg-blue text-ink-950 hover:bg-blue-soft",
  outline: "border border-line-strong text-fg hover:border-blue/60 hover:text-white",
  ghost: "text-fg-muted hover:text-fg",
  quiet: "bg-white/[0.04] text-fg hover:bg-white/[0.08]",
};

export type ButtonProps = HTMLMotionProps<"button"> & { variant?: Variant; size?: "sm" | "md" | "lg" };

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { className, variant = "primary", size = "md", ...props },
  ref,
) {
  return (
    <motion.button
      ref={ref}
      whileTap={{ scale: 0.97 }}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-full font-medium transition-colors duration-200 disabled:pointer-events-none disabled:opacity-40",
        size === "sm" && "h-8 px-3.5 text-[13px]",
        size === "md" && "h-10 px-5 text-sm",
        size === "lg" && "h-12 px-6 text-[15px]",
        styles[variant],
        className,
      )}
      {...props}
    />
  );
});

/** Same look as Button, for links. */
export function buttonClass(variant: Variant = "primary", size: "sm" | "md" | "lg" = "md", className?: string) {
  return cn(
    "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-full font-medium transition-colors duration-200",
    size === "sm" && "h-8 px-3.5 text-[13px]",
    size === "md" && "h-10 px-5 text-sm",
    size === "lg" && "h-12 px-6 text-[15px]",
    styles[variant],
    className,
  );
}
