"use client";

import { useSyncExternalStore } from "react";

/**
 * Shared globe state, so page sections (story chapters, dashboards, panels)
 * can drive the camera and read the selection without prop-drilling into the canvas.
 */
export type GlobeFocus = { kind: "india" } | { kind: "city"; cityId: string } | { kind: "free" };

type GlobeState = {
  focus: GlobeFocus;
  selectedCity: string | null;
  hoveredCity: string | null;
};

let state: GlobeState = { focus: { kind: "india" }, selectedCity: null, hoveredCity: null };
const listeners = new Set<() => void>();

function set(patch: Partial<GlobeState>) {
  state = { ...state, ...patch };
  listeners.forEach((l) => l());
}

export const globeActions = {
  focusIndia: () => set({ focus: { kind: "india" } }),
  focusCity: (cityId: string) => set({ focus: { kind: "city", cityId } }),
  release: () => set({ focus: { kind: "free" } }),
  select: (cityId: string | null) =>
    set({ selectedCity: cityId, focus: cityId ? { kind: "city", cityId } : state.focus }),
  hover: (cityId: string | null) => set({ hoveredCity: cityId }),
};

export function getGlobeState() {
  return state;
}

export function useGlobe<T>(selector: (s: GlobeState) => T): T {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => selector(state),
    () => selector(state),
  );
}
