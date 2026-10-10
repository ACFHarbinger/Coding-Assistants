import { AS_OF } from "@/lib/research";

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-border">
      <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-8 text-sm text-muted-foreground sm:px-6">
        <p>
          Deckwright is a production atlas, researched {AS_OF}. Figures are
          studio statements only when a source is marked Official. Everything
          else is an estimate, a policy reading, or a planning envelope.
        </p>
        <p>
          Store rules for adult material moved in 2025 and can move again.
          Re-read the policy before you ship a pack. This is not legal advice.
        </p>
      </div>
    </footer>
  );
}
