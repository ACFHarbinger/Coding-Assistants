import { docSets } from "./docs";

export type AgentKey = "merged" | "field" | "deck" | "plan" | "dossier";

export const agents: Record<Exclude<AgentKey, "merged">, { name: string; id: string; kind: string; dot: string; folder: string }> = {
  field: { name: "Field plan", id: "bc-543cf4c6", kind: "Interactive brief (Next.js 15)", dot: "bg-[oklch(0.64_0.18_32)]", folder: "field-plan-bc-543cf4c6" },
  deck: { name: "Deckwright atlas", id: "bc-d207fbce", kind: "Interactive atlas (Next.js 16)", dot: "bg-[oklch(0.62_0.1_85)]", folder: "deckwright-bc-d207fbce" },
  plan: { name: "Written plan", id: "bc-d60925d3", kind: "Nine-part written plan", dot: "bg-[oklch(0.72_0.08_160)]", folder: "written-plan-bc-d60925d3" },
  dossier: { name: "Research dossier", id: "bc-803d1a63", kind: "Nine-part research dossier", dot: "bg-[oklch(0.62_0.12_262)]", folder: "research-dossier-bc-803d1a63" },
};

export type NavItem = { label: string; href: string; path: string; anchor?: string; agent: AgentKey; hint?: string };
export type NavGroup = { title: string; agent: AgentKey; items: NavItem[] };

const field = (label: string, anchor?: string): NavItem => ({ label, href: `#/field${anchor ? `#${anchor}` : ""}`, path: "/field", anchor, agent: "field" });
const deck = (label: string, sub: string): NavItem => ({ label, href: `#/deckwright${sub}`, path: `/deckwright${sub}`, agent: "deck" });

export const groups: NavGroup[] = [
  {
    title: "Start",
    agent: "merged",
    items: [
      { label: "Overview", href: "#/overview", path: "/overview", agent: "merged", hint: "All four plans at a glance" },
      { label: "Where the plans differ", href: "#/compare", path: "/compare", agent: "merged", hint: "Disagreements and number checks" },
    ],
  },
  {
    title: "Field plan",
    agent: "field",
    items: [
      field("Whole brief"), field("Defaults", "thesis"), field("Market", "market"), field("Avenues", "avenues"),
      field("Stores", "distribution"), field("Stack", "stack"), field("Systems", "systems"), field("Art", "art"),
      field("Roadmap", "roadmap"), field("Money", "money"), field("Risks", "risks"), field("Sources", "sources"),
    ],
  },
  {
    title: "Deckwright atlas",
    agent: "deck",
    items: [
      deck("Atlas", ""), deck("Market", "/market"), deck("Avenue explorer", "/avenues"), deck("Craft", "/craft"),
      deck("Systems", "/systems"), deck("Roadmap", "/roadmap"), deck("Risks", "/risks"), deck("Sources", "/sources"),
    ],
  },
  ...docSets.map((set) => ({
    title: set.name,
    agent: set.key as AgentKey,
    items: set.docs.map((d) => ({
      label: d.slug === "readme" ? d.short : `${d.slug.slice(0, 2)} · ${d.short}`,
      href: `#/docs/${set.key}/${d.slug}`,
      path: `/docs/${set.key}/${d.slug}`,
      agent: set.key as AgentKey,
    })),
  })),
];

export function agentOfPath(path: string): AgentKey {
  if (path.startsWith("/field")) return "field";
  if (path.startsWith("/deckwright")) return "deck";
  if (path.startsWith("/docs/plan")) return "plan";
  if (path.startsWith("/docs/dossier")) return "dossier";
  return "merged";
}
