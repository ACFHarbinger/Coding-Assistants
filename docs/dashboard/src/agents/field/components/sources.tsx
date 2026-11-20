import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { sources } from "@/lib/plan-data";

export function Sources() {
  return (
    <Accordion type="multiple" className="rounded-2xl border border-border bg-card px-4">
      {sources.map((source) => (
        <AccordionItem key={source.href} value={source.href}>
          <AccordionTrigger className="text-left text-sm hover:no-underline" content={source.title} />
          <AccordionContent
            content={
              <>
                <p>{source.note}</p>
                <p className="mt-2">
                  <a href={source.href} className="break-all">
                    {source.href}
                  </a>
                </p>
              </>
            }
          />
        </AccordionItem>
      ))}
    </Accordion>
  );
}
