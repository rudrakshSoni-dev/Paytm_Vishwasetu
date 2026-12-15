"use client";

import { useLocale } from "next-intl";
import { usePathname, useRouter } from "@/i18n/navigation";
import { cn } from "@/lib/cn";

export function LocaleSwitch({ className }: { className?: string }) {
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  return (
    <div className={cn("flex items-center rounded-full border border-line p-0.5 text-[12px]", className)} role="group" aria-label="Language">
      {(["en", "hi"] as const).map((l) => (
        <button
          key={l}
          type="button"
          onClick={() => router.replace(pathname, { locale: l, scroll: false })}
          aria-pressed={locale === l}
          className={cn(
            "rounded-full px-2.5 py-1 transition-colors",
            locale === l ? "bg-white/10 text-fg" : "text-fg-faint hover:text-fg-muted",
            l === "hi" && "font-deva",
          )}
        >
          {l === "en" ? "EN" : "हि"}
        </button>
      ))}
    </div>
  );
}
