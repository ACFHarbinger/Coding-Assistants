#!/usr/bin/env node
// Physical line cap for hand-authored Rust and TypeScript sources (#158 / I8).
// A line is one newline-terminated record. A final line with no newline counts.
// No generated-code exceptions: every matching file under the roots is counted.

import { readdirSync, readFileSync, statSync } from "node:fs";
import { extname, join } from "node:path";

const MAX_LINES = 500;
const ROOTS = ["crates", "src-tauri", "src", "docs/website/src"];
const EXTENSIONS = new Set([".rs", ".ts", ".tsx"]);
const SKIP_DIRS = new Set(["node_modules", "target", "dist", "build", ".git"]);

function physicalLines(text) {
  if (text.length === 0) return 0;
  const newlines = text.split("\n").length - 1;
  return text.endsWith("\n") ? newlines : newlines + 1;
}

function walk(dir, offenders) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      if (SKIP_DIRS.has(entry.name)) continue;
      walk(join(dir, entry.name), offenders);
      continue;
    }
    if (!EXTENSIONS.has(extname(entry.name))) continue;
    const path = join(dir, entry.name);
    const lines = physicalLines(readFileSync(path, "utf8"));
    if (lines > MAX_LINES) offenders.push({ path, lines });
  }
}

const missing = ROOTS.filter((root) => {
  try {
    return !statSync(root).isDirectory();
  } catch {
    return true;
  }
});
if (missing.length > 0) {
  console.error(`source-length check: missing root(s): ${missing.join(", ")}`);
  process.exit(1);
}

const offenders = [];
for (const root of ROOTS) walk(root, offenders);
offenders.sort((a, b) => b.lines - a.lines || a.path.localeCompare(b.path));

if (offenders.length > 0) {
  console.error(`source-length check: ${offenders.length} file(s) exceed ${MAX_LINES} physical lines`);
  for (const { path, lines } of offenders) {
    console.error(`  ${String(lines).padStart(5)}  ${path}`);
  }
  process.exit(1);
}

console.log(`source-length check: ${ROOTS.join(", ")} are at or below ${MAX_LINES} physical lines`);
