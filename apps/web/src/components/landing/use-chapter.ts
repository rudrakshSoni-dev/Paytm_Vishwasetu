"use client";

import { useEffect, useEffectEvent, useRef } from "react";

/** Fires `onEnter` when the element crosses the middle band of the viewport. */
export function useChapter<T extends HTMLElement>(onEnter: () => void) {
  const ref = useRef<T>(null);
  const enter = useEffectEvent(onEnter);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver((entries) => entries.forEach((e) => e.isIntersecting && enter()), {
      rootMargin: "-45% 0px -45% 0px",
    });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return ref;
}
