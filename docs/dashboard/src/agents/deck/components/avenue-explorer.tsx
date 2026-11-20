"use client";

import { useMemo, useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  DEFAULT_BRIEF,
  recommend,
  type AdultPlan,
  type ArtDepth,
  type Brief,
  type CodeHome,
  type ConsoleIntent,
  type Mechanic,
  type Pace,
  type TeamSize,
} from "@/lib/recommend";
import { cn } from "cn";

const PRESETS: { name: string; brief: Brief }[] = [
  {
    name: "Recommended",
    brief: DEFAULT_BRIEF,
  },
  {
    name: "Solo nights",
    brief: {
      team: 1,
      pace: "nights",
      console: "pc-only",
      adult: "split",
      art: "illustrated",
      code: "gdscript",
      mechanic: "forecast",
    },
  },
  {
    name: "Three, full time",
    brief: {
      team: 3,
      pace: "full",
      console: "later",
      adult: "split",
      art: "illustrated",
      code: "csharp",
      mechanic: "forecast",
    },
  },
];

export function AvenueExplorer() {
  const [brief, setBrief] = useState<Brief>(DEFAULT_BRIEF);
  const plan = useMemo(() => recommend(brief), [brief]);

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,18rem)_minmax(0,1fr)]">
      <Card>
        <CardHeader>
          <CardTitle>Constraints</CardTitle>
          <CardDescription>
            The recommendation on the right is computed from these choices.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-5">
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((preset) => (
              <Button
                key={preset.name}
                type="button"
                size="sm"
                variant={sameBrief(preset.brief, brief) ? "default" : "outline"}
                onClick={() => setBrief(preset.brief)}
              >
                {preset.name}
              </Button>
            ))}
          </div>
          <Field
            label="Team"
            content={
              <Choice
                value={brief.team}
                options={[
                  [1, "1"],
                  [2, "2"],
                  [3, "3"],
                ]}
                onChange={(team) => setBrief({ ...brief, team })}
              />
            }
          />
          <Field
            label="Pace"
            content={
              <Choice
                value={brief.pace}
                options={[
                ["nights", "Nights"],
                ["half", "Half time"],
                ["full", "Full time"],
                ]}
                onChange={(pace) => setBrief({ ...brief, pace })}
              />
            }
          />
          <Field
            label="Consoles"
            content={
              <Choice
                value={brief.console}
                options={[
                ["pc-only", "PC only"],
                ["later", "After PC"],
                ["required", "Required"],
                ]}
                onChange={(console) => setBrief({ ...brief, console })}
              />
            }
          />
          <Field
            label="Cosmetics"
            content={
              <Choice
                value={brief.adult}
                options={[
                ["wardrobe", "No separate pack"],
                ["split", "Separate pack"],
                ["in-base", "Inside the base game"],
                ]}
                onChange={(adult) => setBrief({ ...brief, adult })}
              />
            }
          />
          <Field
            label="Art depth"
            content={
              <Choice
                value={brief.art}
                options={[
                ["system", "Systemic"],
                ["illustrated", "Painted stills"],
                ["animated", "Animated cast"],
                ]}
                onChange={(art) => setBrief({ ...brief, art })}
              />
            }
          />
          <Field
            label="Language you want to live in"
            content={
              <Choice
                value={brief.code}
                options={[
                ["gdscript", "GDScript"],
                ["csharp", "C#"],
                ["typescript", "TypeScript"],
                ["rust", "Rust"],
                ]}
                onChange={(code) => setBrief({ ...brief, code })}
              />
            }
          />
          <Field
            label="Combat shape"
            content={
              <Choice
                value={brief.mechanic}
                options={[
                ["forecast", "Forecast"],
                ["lanes", "Lanes"],
                ["party", "Party"],
                ]}
                onChange={(mechanic) => setBrief({ ...brief, mechanic })}
              />
            }
          />
        </CardContent>
      </Card>

      <div className="flex flex-col gap-4">
        <Card className="border-primary/30">
          <CardHeader>
            <CardTitle className="text-2xl">{plan.engine}</CardTitle>
            <CardDescription className="text-base leading-relaxed text-foreground/80">
              {plan.engineWhy}
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <Block title="Balance foundry" body={plan.foundry} />
            <Block title={plan.mechanic} body={plan.mechanicWhy} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Content split</CardTitle>
            <CardDescription className="text-base leading-relaxed text-foreground/80">
              {plan.content}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ol className="flex flex-col gap-2">
              {plan.stores.map((step, index) => (
                <li key={step} className="flex gap-3 text-sm leading-relaxed">
                  <span className="font-mono text-xs text-primary">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <span>{step}</span>
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>

        <div className="grid gap-3 sm:grid-cols-3">
          <Metric label="Cast" value={plan.scope.characters} />
          <Metric label="Cards" value={plan.scope.cards} />
          <Metric label="Paintings" value={plan.scope.illustrations} />
        </div>
        <p className="text-sm text-muted-foreground">{plan.scope.envelope}</p>

        <Card>
          <CardHeader>
            <CardTitle>First ninety days</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col gap-2 text-sm leading-relaxed">
              {plan.firstNinety.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <div className="flex flex-col gap-2">
          {plan.warnings.map((warning) => (
            <div
              key={warning.text}
              className={cn(
                "rounded-lg border px-3 py-2 text-sm leading-relaxed",
                warning.severity === "stop" &&
                  "border-primary/40 bg-primary/8 text-foreground",
                warning.severity === "watch" && "border-border bg-accent",
                warning.severity === "note" && "border-border bg-card",
              )}
            >
              <Badge
                variant={warning.severity === "stop" ? "default" : "outline"}
                className="mb-1"
              >
                {warning.severity}
              </Badge>
              <p>{warning.text}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function Field({
  label,
  content,
}: {
  label: string;
  content?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-2">
      <p className="font-mono text-[0.68rem] tracking-wider text-muted-foreground uppercase">
        {label}
      </p>
      {content}
    </div>
  );
}

function Choice<T extends string | number>({
  value,
  options,
  onChange,
}: {
  value: T;
  options: [T, string][];
  onChange: (value: T) => void;
}) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {options.map(([option, label]) => (
        <Button
          key={String(option)}
          type="button"
          size="sm"
          variant={option === value ? "secondary" : "outline"}
          onClick={() => onChange(option)}
        >
          {label}
        </Button>
      ))}
    </div>
  );
}

function Block({ title, body }: { title: string; body: string }) {
  return (
    <div>
      <p className="font-heading text-base">{title}</p>
      <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{body}</p>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-card px-3 py-3 ring-1 ring-foreground/10">
      <p className="font-mono text-[0.68rem] tracking-wider text-primary uppercase">
        {label}
      </p>
      <p className="mt-1 text-sm leading-snug">{value}</p>
    </div>
  );
}

function sameBrief(a: Brief, b: Brief) {
  return (
    a.team === b.team &&
    a.pace === b.pace &&
    a.console === b.console &&
    a.adult === b.adult &&
    a.art === b.art &&
    a.code === b.code &&
    a.mechanic === b.mechanic
  );
}

export type { AdultPlan, ArtDepth, CodeHome, ConsoleIntent, Mechanic, Pace, TeamSize };
