"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { stacks } from "@/lib/plan-data";

const priorities = [
  {
    id: "desktop",
    label: "Desktop first",
    pick: "godot",
    reason:
      "Godot 4 with a C# rules assembly. You ship Windows, macOS, and Linux without a license negotiation, and the balance lab calls the same code the player runs.",
  },
  {
    id: "mobile",
    label: "Mobile within a year",
    pick: "unity",
    reason:
      "Unity 6 if a SFW mobile port is a year-one requirement. You pay for that in editor weight and in whatever the current license says. Re-read it the week you start.",
  },
  {
    id: "lab",
    label: "Research lab first",
    pick: "godot",
    reason:
      "Still Godot. A custom engine feels like the research choice and mostly produces a second unfinished renderer. Keep Python on the logs, not on the rules.",
  },
] as const;

export function Stacks() {
  const [priority, setPriority] =
    useState<(typeof priorities)[number]["id"]>("desktop");
  const active = priorities.find((item) => item.id === priority) ?? priorities[0];
  const chosen = stacks.find((item) => item.id === active.pick);

  return (
    <div className="space-y-6">
      <div>
        <p className="font-mono text-[11px] tracking-[0.16em] text-muted-foreground uppercase">
          What are you optimizing for?
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          {priorities.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setPriority(item.id)}
              className={`rounded-full border px-3 py-1.5 text-sm transition-colors ${
                item.id === priority
                  ? "border-primary bg-primary text-primary-foreground"
                  : "border-border bg-card hover:bg-muted"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
        <p className="mt-4 max-w-3xl text-sm leading-relaxed md:text-base">
          <span className="text-[oklch(0.84_0.11_85)]">{chosen?.name}. </span>
          {active.reason}
        </p>
      </div>

      <Tabs defaultValue="godot">
        <TabsList className="h-auto w-full flex-wrap justify-start">
          {stacks.map((stack) => (
            <TabsTrigger key={stack.id} value={stack.id} className="px-3">
              {stack.name}
            </TabsTrigger>
          ))}
        </TabsList>
        {stacks.map((stack) => (
          <TabsContent key={stack.id} value={stack.id} className="mt-4">
            <div className="rounded-2xl border border-border bg-card p-5 md:p-6">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="font-display text-2xl font-medium">{stack.name}</h3>
                {stack.id === active.pick ? <Badge>Fits this priority</Badge> : null}
              </div>
              <dl className="mt-5 grid gap-4 md:grid-cols-2">
                <Fact label="Cost" value={stack.cost} />
                <Fact label="Best at" value={stack.best} />
                <Fact label="Language" value={stack.language} />
                <Fact label="Desktop" value={stack.desktop} />
                <Fact label="Mobile later" value={stack.mobile} />
                <Fact label="Balance lab" value={stack.lab} />
              </dl>
              <p className="mt-5 border-t border-border pt-4 text-sm leading-relaxed">
                {stack.verdict}
              </p>
            </div>
          </TabsContent>
        ))}
      </Tabs>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="font-mono text-[11px] tracking-[0.16em] text-muted-foreground uppercase">
        {label}
      </dt>
      <dd className="mt-1 text-sm leading-relaxed">{value}</dd>
    </div>
  );
}
