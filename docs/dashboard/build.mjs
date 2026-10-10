// Builds the merged dashboard into ONE self-contained file: index.html (JS, CSS and fonts inlined).
// Usage (from docs/dashboard): npm install && npm run build
import { build } from "esbuild";
import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const src = path.join(here, "src");
mkdirSync(path.join(here, "dist"), { recursive: true });

// 1. Tailwind CSS v4 (scans src/, including both agents' components).
execFileSync("npx", ["@tailwindcss/cli", "-i", "src/styles.css", "-o", "dist/app.css", "--minify"], { cwd: here, stdio: "inherit" });

// 2. Fonts used by the agents (Outfit, Fraunces, Geist Mono, IBM Plex Mono), Latin subset, inlined.
const font = (family, file, weight) => {
  const data = readFileSync(path.join(here, "node_modules", file)).toString("base64");
  return `@font-face{font-family:"${family}";font-style:normal;font-display:swap;font-weight:${weight};src:url(data:font/woff2;base64,${data}) format("woff2")}`;
};
const fonts = [
  font("Outfit Variable", "@fontsource-variable/outfit/files/outfit-latin-wght-normal.woff2", "100 900"),
  font("Fraunces Variable", "@fontsource-variable/fraunces/files/fraunces-latin-wght-normal.woff2", "100 900"),
  font("Geist Mono", "@fontsource/geist-mono/files/geist-mono-latin-400-normal.woff2", "400"),
  font("Geist Mono", "@fontsource/geist-mono/files/geist-mono-latin-500-normal.woff2", "500"),
  font("IBM Plex Mono", "@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-400-normal.woff2", "400"),
  font("IBM Plex Mono", "@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-500-normal.woff2", "500"),
].join("");

// 3. Bundle. "@/..." resolves inside whichever agent folder the importing file lives in,
//    so each agent's code keeps its own imports unchanged; Next.js modules map to shims.
const agentAlias = {
  name: "agent-alias",
  setup(b) {
    b.onResolve({ filter: /^@\// }, (args) => {
      const m = /src[\\/]agents[\\/](field|deck)[\\/]/.exec(args.importer);
      if (!m) return { errors: [{ text: `"@/" import outside an agent folder: ${args.path} in ${args.importer}` }] };
      const base = path.join(src, "agents", m[1], args.path.slice(2));
      for (const ext of [".tsx", ".ts", "/index.tsx", "/index.ts"]) if (existsSync(base + ext)) return { path: base + ext };
      return { errors: [{ text: `cannot resolve ${args.path}` }] };
    });
    b.onResolve({ filter: /^@agents\/pages$/ }, () => ({ path: path.join(src, "agents/pages.ts") }));
    b.onResolve({ filter: /^next\/link$/ }, () => ({ path: path.join(src, "shims/next-link.tsx") }));
    b.onResolve({ filter: /^next\/navigation$/ }, () => ({ path: path.join(src, "shims/next-navigation.ts") }));
  },
};

await build({
  entryPoints: [path.join(src, "main.tsx")],
  bundle: true,
  minify: true,
  format: "iife",
  target: ["es2020"],
  jsx: "automatic",
  loader: { ".md": "text" },
  define: { "process.env.NODE_ENV": '"production"' },
  plugins: [agentAlias],
  outfile: path.join(here, "dist/app.js"),
  logLevel: "info",
});

const css = fonts + readFileSync(path.join(here, "dist/app.css"), "utf8");
const js = readFileSync(path.join(here, "dist/app.js"), "utf8").replace(/<\/script/gi, "<\\/script");
const icon =
  "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%23c2410c'/%3E%3Crect x='9' y='7' width='14' height='18' rx='2' fill='none' stroke='%23fff7ed' stroke-width='2'/%3E%3Cpath d='M13 12h6M13 16h6M13 20h3' stroke='%23fff7ed' stroke-width='2' stroke-linecap='round'/%3E%3C/svg%3E";
const html = `<!doctype html>
<html lang="en" class="pal-night dark">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="description" content="Rogue Play: merged dashboard of the four 'AI game development plan' agents — Field plan, Deckwright atlas, written plan and research dossier for the anime roguelike deckbuilder." />
<title>Rogue Play · Merged plan dashboard</title>
<link rel="icon" href="${icon}" />
<style>${css}</style>
</head>
<body>
<div id="root"></div>
<noscript>This dashboard needs JavaScript enabled.</noscript>
<script>${js}</script>
</body>
</html>
`;
writeFileSync(path.join(here, "index.html"), html);
console.log(`index.html written (${(html.length / 1024).toFixed(0)} KB)`);
