// Usage: node scripts/merge-messages.mjs <patch.json>  — patch has { en: {...}, hi: {...} } deep-merged into messages.
import { readFileSync, writeFileSync } from "node:fs";
const patch = JSON.parse(readFileSync(process.argv[2], "utf8"));
const merge = (a, b) => {
  for (const [k, v] of Object.entries(b)) {
    a[k] = v && typeof v === "object" && !Array.isArray(v) ? merge(a[k] ?? {}, v) : v;
  }
  return a;
};
for (const locale of ["en", "hi"]) {
  const file = `src/messages/${locale}.json`;
  const current = JSON.parse(readFileSync(file, "utf8"));
  writeFileSync(file, JSON.stringify(merge(current, patch[locale] ?? {}), null, 2) + "\n");
}
console.log("merged");
