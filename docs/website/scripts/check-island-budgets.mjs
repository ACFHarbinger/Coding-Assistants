#!/usr/bin/env node
// Per-island performance budgets. Run after `vite build` (`npm run
// check:budgets`, wired into `postbuild` — see package.json) and asserts
// each *foreign-root* island's own built chunk(s) stay under the per-island
// budget: ≤ 300 kB gzip of additional vendor code loaded at that island's
// "open" moment.
//
// There are currently no foreign-root islands: the Aurelia/Apollo islands
// were removed with the previous product, and the Astro island is a prebuilt
// static page outside this build's JS bundle. ISLANDS is intentionally
// empty — add a `{ name, pattern }` entry if a future island ships its own
// code-split chunk.

import { readFileSync, readdirSync, existsSync } from "node:fs";
import { gzipSync } from "node:zlib";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DIST_ASSETS = path.join(__dirname, "..", "dist", "assets");
const BUDGET_BYTES = 300 * 1024; // 300 kB gzip, per island.

const ISLANDS = [];

function formatKb(bytes) {
  return `${(bytes / 1024).toFixed(1)} kB`;
}

if (!existsSync(DIST_ASSETS)) {
  console.error(`[check-island-budgets] ${path.relative(process.cwd(), DIST_ASSETS)} not found — run \`vite build\` first.`);
  process.exit(1);
}

const files = readdirSync(DIST_ASSETS);
let failed = false;

for (const island of ISLANDS) {
  const matches = files.filter((f) => island.pattern.test(f));
  if (matches.length === 0) {
    console.warn(`[check-island-budgets] no chunk matched for "${island.name}" (pattern ${island.pattern}) — skipping.`);
    continue;
  }
  const totalGzip = matches.reduce((sum, f) => sum + gzipSync(readFileSync(path.join(DIST_ASSETS, f))).length, 0);
  const status = totalGzip <= BUDGET_BYTES ? "OK" : "OVER BUDGET";
  if (totalGzip > BUDGET_BYTES) failed = true;
  console.log(
    `[check-island-budgets] ${island.name}: ${formatKb(totalGzip)} gzip (budget ${formatKb(BUDGET_BYTES)}) — ${status}` +
      ` [${matches.join(", ")}]`
  );
}

if (ISLANDS.length === 0) {
  console.log("[check-island-budgets] no foreign-root islands — nothing to budget.");
}

if (failed) {
  console.error("[check-island-budgets] one or more islands exceeded their gzip budget.");
  process.exit(1);
}
