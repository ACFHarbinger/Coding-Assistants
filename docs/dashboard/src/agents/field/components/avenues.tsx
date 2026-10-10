"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { avenues } from "@/lib/plan-data";

export function Avenues() {
  const [id, setId] = useState(avenues[0].id);
  const avenue = avenues.find((item) => item.id === id) ?? avenues[0];

  return (
    <div>
      <div className="flex flex-wrap gap-2">
        {avenues.map((item) => (
          <Button
            key={item.id}
            type="button"
            size="sm"
            variant={item.id === id ? "default" : "outline"}
            onClick={() => setId(item.id)}
            className="h-auto max-w-full py-1.5 whitespace-normal"
          >
            {item.name}
          </Button>
        ))}
      </div>

      <article className="mt-6 overflow-hidden rounded-2xl border border-border bg-card">
        <div className="flex flex-wrap items-center gap-3 border-b border-border px-5 py-4 md:px-6">
          <h3 className="font-display text-2xl font-medium md:text-3xl">
            {avenue.name}
          </h3>
          <Badge variant={avenue.id === "mobile-f2p" ? "destructive" : "secondary"}>
            {avenue.stance}
          </Badge>
        </div>
        <div className="grid gap-6 px-5 py-6 md:grid-cols-2 md:px-6">
          <Field label="Who it fits" body={avenue.fit} />
          <Field label="How the money works" body={avenue.money} />
          <Field label="What the player sees" body={avenue.content} />
          <Field label="What you give up" body={avenue.givesUp} />
        </div>
        <ol className="grid gap-3 border-t border-border bg-muted/40 px-5 py-5 md:grid-cols-2 md:px-6">
          {avenue.shape.map((step, index) => (
            <li key={step} className="flex gap-3 text-sm leading-relaxed">
              <span className="font-mono text-xs text-primary">
                {String(index + 1).padStart(2, "0")}
              </span>
              <span>{step}</span>
            </li>
          ))}
        </ol>
      </article>
    </div>
  );
}

function Field({ label, body }: { label: string; body: string }) {
  return (
    <div>
      <h4 className="font-mono text-[11px] tracking-[0.16em] text-muted-foreground uppercase">
        {label}
      </h4>
      <p className="mt-2 text-sm leading-relaxed md:text-[15px]">{body}</p>
    </div>
  );
}
