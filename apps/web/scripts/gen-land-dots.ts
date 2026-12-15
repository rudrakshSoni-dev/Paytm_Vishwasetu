/**
 * Generates evenly distributed land points for the globe from Natural Earth (world-atlas 50m).
 * Output: public/globe/land-dots.json → flat [lat, lng, lat, lng, ...] rounded to 0.1°.
 * Run: pnpm gen:land-dots
 */
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { geoContains } from "d3-geo";
import { feature } from "topojson-client";
import type { Topology, GeometryCollection } from "topojson-specification";

const require = createRequire(import.meta.url);
const topo = JSON.parse(
  readFileSync(require.resolve("world-atlas/land-50m.json"), "utf8"),
) as Topology<{ land: GeometryCollection }>;
const land = feature(topo, topo.objects.land);

const SAMPLES = 26000;
const golden = Math.PI * (3 - Math.sqrt(5));
const out: number[] = [];

for (let i = 0; i < SAMPLES; i++) {
  const y = 1 - (i / (SAMPLES - 1)) * 2;
  const lat = (Math.asin(y) * 180) / Math.PI;
  const lng = ((((golden * i * 180) / Math.PI) % 360) + 540) % 360 - 180;
  if (lat < -60) continue; // Antarctica adds noise without meaning for our corridors
  if (geoContains(land, [lng, lat])) out.push(+lat.toFixed(1), +lng.toFixed(1));
}

writeFileSync("public/globe/land-dots.json", JSON.stringify(out));
console.log(`land dots: ${out.length / 2}`);
