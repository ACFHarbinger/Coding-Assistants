// Mount points for the two agent-built sites. Their pages and components are kept as the
// agents wrote them under src/agents/; only the Next.js runtime is replaced by the shims.
import {
  FieldHome, DeckHome, DeckMarket, DeckAvenues, DeckCraft, DeckSystems, DeckRoadmap, DeckRisks, DeckSources,
  DeckNotFound, DeckHeader, DeckFooter,
} from "@agents/pages";

export function FieldView() {
  return (
    <div className="view-field">
      <FieldHome />
    </div>
  );
}

const deckPages: Record<string, () => React.ReactNode> = {
  "": DeckHome,
  "/market": DeckMarket,
  "/avenues": DeckAvenues,
  "/craft": DeckCraft,
  "/systems": DeckSystems,
  "/roadmap": DeckRoadmap,
  "/risks": DeckRisks,
  "/sources": DeckSources,
};

export function DeckView({ sub }: { sub: string }) {
  const Page = deckPages[sub] ?? DeckNotFound;
  // Same body structure as Deckwright's app/layout.tsx.
  return (
    <div className="view-deck flex min-h-full flex-col">
      <DeckHeader />
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-6">
        <Page />
      </main>
      <DeckFooter />
    </div>
  );
}
