import type { SVGProps } from "react";

const base = { viewBox: "0 0 20 20", fill: "none", stroke: "currentColor", strokeWidth: 1.4, strokeLinecap: "round", strokeLinejoin: "round" } as const;

export const Icons = {
  today: (p: SVGProps<SVGSVGElement>) => (
    <svg {...base} {...p}><circle cx="10" cy="10" r="6.5" /><path d="M10 6.5V10l2.5 1.5" /></svg>
  ),
  planner: (p: SVGProps<SVGSVGElement>) => (
    <svg {...base} {...p}><circle cx="10" cy="4.5" r="1.8" /><circle cx="4.5" cy="14.5" r="1.8" /><circle cx="15.5" cy="14.5" r="1.8" /><path d="M9 6 5.5 12.8M11 6l3.5 6.8M6.3 14.5h7.4" /></svg>
  ),
  documents: (p: SVGProps<SVGSVGElement>) => (
    <svg {...base} {...p}><path d="M5.5 2.5h6l3 3v12h-9z" /><path d="M11.5 2.5v3h3M8 10h4.5M8 13h4.5" /></svg>
  ),
  forex: (p: SVGProps<SVGSVGElement>) => (
    <svg {...base} {...p}><path d="M3 14.5 7.5 9l3 3L17 5" /><path d="M13 5h4v4" /></svg>
  ),
  payments: (p: SVGProps<SVGSVGElement>) => (
    <svg {...base} {...p}><path d="M3 7h11.5M11 3.5 14.5 7 11 10.5M17 13H5.5M9 9.5 5.5 13 9 16.5" /></svg>
  ),
  inbox: (p: SVGProps<SVGSVGElement>) => (
    <svg {...base} {...p}><path d="M5 8a5 5 0 0 1 10 0v3.5l1.5 2.5h-13L5 11.5z" /><path d="M8.5 16.5a1.6 1.6 0 0 0 3 0" /></svg>
  ),
  settings: (p: SVGProps<SVGSVGElement>) => (
    <svg {...base} {...p}><circle cx="10" cy="10" r="2.3" /><path d="M10 2.5v2M10 15.5v2M17.5 10h-2M4.5 10h-2M15.3 4.7l-1.4 1.4M6.1 13.9l-1.4 1.4M15.3 15.3l-1.4-1.4M6.1 6.1 4.7 4.7" /></svg>
  ),
  out: (p: SVGProps<SVGSVGElement>) => (
    <svg {...base} {...p}><path d="M8 4H4.5v12H8M12 6.5 15.5 10 12 13.5M15.5 10H7.5" /></svg>
  ),
};
