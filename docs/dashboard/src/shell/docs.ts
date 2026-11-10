// The two written plans, imported straight from docs/archive/moon/reports and docs/archive/moon/research so the dashboard never
// carries a second copy. esbuild bundles them as text at build time.
import d00 from "../../../archive/moon/reports/written-plan-bc-d60925d3/docs/00-executive-summary.md";
import d01 from "../../../archive/moon/reports/written-plan-bc-d60925d3/docs/01-market-analysis.md";
import d02 from "../../../archive/moon/reports/written-plan-bc-d60925d3/docs/02-distribution-and-monetization.md";
import d03 from "../../../archive/moon/reports/written-plan-bc-d60925d3/docs/03-tech-stack.md";
import d04 from "../../../archive/moon/reports/written-plan-bc-d60925d3/docs/04-ml-and-optimization-opportunities.md";
import d05 from "../../../archive/moon/reports/written-plan-bc-d60925d3/docs/05-ai-assisted-art-pipeline.md";
import d06 from "../../../archive/moon/reports/written-plan-bc-d60925d3/docs/06-art-learning-roadmap.md";
import d07 from "../../../archive/moon/reports/written-plan-bc-d60925d3/docs/07-production-plan.md";
import d08 from "../../../archive/moon/reports/written-plan-bc-d60925d3/docs/08-sources.md";
import dReadme from "../../../archive/moon/reports/written-plan-bc-d60925d3/REPO_README.md";
import r00 from "../../../archive/moon/research/research-dossier-bc-803d1a63/docs/00-executive-summary.md";
import r01 from "../../../archive/moon/research/research-dossier-bc-803d1a63/docs/01-market-analysis.md";
import r02 from "../../../archive/moon/research/research-dossier-bc-803d1a63/docs/02-distribution-monetization-compliance.md";
import r03 from "../../../archive/moon/research/research-dossier-bc-803d1a63/docs/03-tech-stack.md";
import r04 from "../../../archive/moon/research/research-dossier-bc-803d1a63/docs/04-ml-and-optimization.md";
import r05 from "../../../archive/moon/research/research-dossier-bc-803d1a63/docs/05-ai-augmented-development.md";
import r06 from "../../../archive/moon/research/research-dossier-bc-803d1a63/docs/06-art-learning-path.md";
import r07 from "../../../archive/moon/research/research-dossier-bc-803d1a63/docs/07-roadmap-budget-risks.md";
import r08 from "../../../archive/moon/research/research-dossier-bc-803d1a63/docs/08-sources.md";
import rReadme from "../../../archive/moon/research/research-dossier-bc-803d1a63/REPO_README.md";

export type Doc = { slug: string; file: string; text: string; title: string; short: string };
export type DocSet = { key: "plan" | "dossier"; agent: string; name: string; folder: string; docs: Doc[] };

function mk(file: string, text: string): Doc {
  const slug = file.replace(/\.md$/, "").replace(/^docs\//, "");
  const h1 = /^#\s+(.+)$/m.exec(text)?.[1]?.trim() ?? slug;
  const short = h1.replace(/^\d\d\s*[—-]\s*/, "");
  return { slug: slug === "REPO_README" ? "readme" : slug, file, text, title: h1, short: slug === "REPO_README" ? "Repository README" : short };
}

export const docSets: DocSet[] = [
  {
    key: "plan",
    agent: "bc-d60925d3",
    name: "Written plan",
    folder: "reports/written-plan-bc-d60925d3",
    docs: [
      mk("docs/00-executive-summary.md", d00), mk("docs/01-market-analysis.md", d01),
      mk("docs/02-distribution-and-monetization.md", d02), mk("docs/03-tech-stack.md", d03),
      mk("docs/04-ml-and-optimization-opportunities.md", d04), mk("docs/05-ai-assisted-art-pipeline.md", d05),
      mk("docs/06-art-learning-roadmap.md", d06), mk("docs/07-production-plan.md", d07),
      mk("docs/08-sources.md", d08), mk("REPO_README.md", dReadme),
    ],
  },
  {
    key: "dossier",
    agent: "bc-803d1a63",
    name: "Research dossier",
    folder: "research/research-dossier-bc-803d1a63",
    docs: [
      mk("docs/00-executive-summary.md", r00), mk("docs/01-market-analysis.md", r01),
      mk("docs/02-distribution-monetization-compliance.md", r02), mk("docs/03-tech-stack.md", r03),
      mk("docs/04-ml-and-optimization.md", r04), mk("docs/05-ai-augmented-development.md", r05),
      mk("docs/06-art-learning-path.md", r06), mk("docs/07-roadmap-budget-risks.md", r07),
      mk("docs/08-sources.md", r08), mk("REPO_README.md", rReadme),
    ],
  },
];

export function findDoc(setKey: string, slug: string) {
  const set = docSets.find((s) => s.key === setKey);
  const doc = set?.docs.find((d) => d.slug === slug);
  return { set, doc };
}
