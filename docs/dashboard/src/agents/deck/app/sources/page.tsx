import type { Metadata } from "next";
import { PageIntro } from "@/components/page-intro";
import { Badge } from "@/components/ui/badge";
import { AS_OF, sources } from "@/lib/research";

export const metadata: Metadata = {
  title: "Sources",
  description:
    "The ledger behind Deckwright: official statements, estimates, and store policies.",
};

export default function SourcesPage() {
  return (
    <div>
      <PageIntro
        kicker="Sources"
        title="The ledger"
        lede={`Collected ${AS_OF}. Official means a studio, a platform, or a public office said it. Estimate means a model on top of public Steam or app-store signals. Policy means a rule you can be rejected under. Secondary means a press retelling of someone else’s number. When two models disagree, both are listed.`}
      />
      <div className="flex flex-col gap-4">
        {sources.map((source) => (
          <article
            key={source.id}
            id={source.id}
            className="scroll-mt-20 rounded-xl bg-card p-4 ring-1 ring-foreground/10"
          >
            <div className="flex flex-wrap items-center gap-2">
              <p className="font-mono text-xs text-primary">{source.id}</p>
              <Badge variant="outline">{source.kind}</Badge>
              <p className="text-xs text-muted-foreground">{source.when}</p>
            </div>
            <h2 className="mt-2 text-2xl">
              <a href={source.url} className="hover:underline">
                {source.title}
              </a>
            </h2>
            <p className="text-sm text-muted-foreground">{source.outlet}</p>
            <p className="mt-2 text-sm leading-relaxed">{source.summary}</p>
          </article>
        ))}
      </div>
    </div>
  );
}
