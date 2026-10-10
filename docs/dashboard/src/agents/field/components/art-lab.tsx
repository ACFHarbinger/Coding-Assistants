"use client";

import { useState } from "react";
import { artLevels } from "@/lib/plan-data";

export function ArtLab() {
  const [id, setId] = useState(artLevels[0].id);
  const level = artLevels.find((item) => item.id === id) ?? artLevels[0];
  const index = artLevels.findIndex((item) => item.id === id);

  return (
    <div>
      <div className="grid gap-2 sm:grid-cols-4">
        {artLevels.map((item, itemIndex) => {
          const selected = item.id === id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setId(item.id)}
              className={`rounded-xl border px-3 py-3 text-left transition-colors ${
                selected
                  ? "border-primary bg-primary/15"
                  : "border-border bg-card hover:bg-muted"
              }`}
            >
              <span className="font-mono text-[11px] tracking-[0.14em] text-primary uppercase">
                Level {itemIndex + 1}
              </span>
              <span className="mt-1 block font-display text-lg leading-tight">
                {item.name}
              </span>
              <span className="mt-1 block text-xs text-muted-foreground">
                {item.coding}
              </span>
            </button>
          );
        })}
      </div>

      <div className="mt-4 rounded-2xl border border-border bg-card p-5 md:p-6">
        <p className="font-mono text-[11px] tracking-[0.16em] text-muted-foreground uppercase">
          Coding equivalent · {level.coding}
        </p>
        <h3 className="mt-2 font-display text-3xl font-medium">
          {index + 1}. {level.name}
        </h3>
        <div className="mt-6 grid gap-5 md:grid-cols-2">
          <Block label="You" body={level.human} />
          <Block label="The agent" body={level.agent} />
          <Block label="Done looks like" body={level.done} />
          <Block label="The failure" body={level.failure} />
        </div>
      </div>
    </div>
  );
}

function Block({ label, body }: { label: string; body: string }) {
  return (
    <div>
      <h4 className="font-mono text-[11px] tracking-[0.16em] text-[oklch(0.84_0.11_85)] uppercase">
        {label}
      </h4>
      <p className="mt-2 text-sm leading-relaxed">{body}</p>
    </div>
  );
}
