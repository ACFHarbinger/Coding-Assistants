"use client";

import { useState } from "react";
import { roadmap } from "@/lib/plan-data";

const sizes = ["1", "2", "3"] as const;

const notes: Record<(typeof sizes)[number], string> = {
  "1": "Solo, about two years to a desktop 1.0 if the game stays one character. Art practice runs beside the sim. It does not gate the first playable.",
  "2": "Two people, if one of them can already draw or is willing to make drawing the job. The win is overlap, not a bigger game.",
  "3": "Three people. Spend the third seat on playtests, audio, and the store, or on a second engineer for tools. Do not spend it on a second fighter.",
};

export function Roadmap() {
  const [size, setSize] = useState<(typeof sizes)[number]>("1");
  const steps = roadmap[size];

  return (
    <div>
      <div className="flex flex-wrap gap-2">
        {sizes.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setSize(item)}
            className={`rounded-full border px-4 py-1.5 text-sm ${
              item === size
                ? "border-primary bg-primary text-primary-foreground"
                : "border-border bg-card hover:bg-muted"
            }`}
          >
            {item} {item === "1" ? "person" : "people"}
          </button>
        ))}
      </div>
      <p className="mt-4 max-w-3xl text-sm leading-relaxed text-muted-foreground md:text-base">
        {notes[size]}
      </p>
      <ol className="mt-6 space-y-3">
        {steps.map((step, index) => (
          <li
            key={step.phase}
            className="grid gap-2 rounded-xl border border-border bg-card px-4 py-4 md:grid-cols-[7rem_minmax(0,14rem)_minmax(0,1fr)] md:items-start md:gap-4"
          >
            <span className="font-mono text-xs tracking-[0.14em] text-primary uppercase">
              {String(index + 1).padStart(2, "0")}
            </span>
            <span>
              <span className="block font-display text-xl leading-tight">
                {step.phase}
              </span>
              <span className="mt-1 block text-xs text-muted-foreground">
                {step.span}
              </span>
            </span>
            <span className="text-sm leading-relaxed">{step.outcome}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
