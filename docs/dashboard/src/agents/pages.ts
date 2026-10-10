// Barrel of the two agent sites' entry points. The shell imports this as "@agents/pages"
// (see build.mjs); tsconfig.json maps it to src/shell/agent-pages.d.ts so the shell can be
// type-checked separately from the agents' code (each agent has its own "@/" alias config).
export { default as FieldHome } from "./field/app/page";
export { default as DeckHome } from "./deck/app/page";
export { default as DeckMarket } from "./deck/app/market/page";
export { default as DeckAvenues } from "./deck/app/avenues/page";
export { default as DeckCraft } from "./deck/app/craft/page";
export { default as DeckSystems } from "./deck/app/systems/page";
export { default as DeckRoadmap } from "./deck/app/roadmap/page";
export { default as DeckRisks } from "./deck/app/risks/page";
export { default as DeckSources } from "./deck/app/sources/page";
export { default as DeckNotFound } from "./deck/app/not-found";
export { SiteHeader as DeckHeader } from "./deck/components/site-header";
export { SiteFooter as DeckFooter } from "./deck/components/site-footer";
