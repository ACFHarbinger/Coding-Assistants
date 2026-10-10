"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { cn } from "cn";

const rungs = [
  {
    id: "ask",
    name: "Ask",
    coding:
      "You open a browser chat and ask how a Godot resource differs from a node, or whether a binomial model is the right likelihood for a card’s win rate. Nothing is written into the repo.",
    art: "You ask how a jaw sits on a skull, or which limited palette will survive at card size. You do not accept an image as the answer.",
    allow: "Questions, critiques of a sketch you already made, reading lists.",
    refuse: "A finished illustration, a finished mechanic, a prompt you paste into a generator and ship.",
    tools: "Any chat model in the browser. A shelf of books you own. Drawabox for boxes.",
  },
  {
    id: "boilerplate",
    name: "Boilerplate",
    coding:
      "The agent writes the empty card resource, the save schema, the test that loads every card and checks the fields. You designed the fields.",
    art: "An MCP client creates the .kra file, the named layers (line, shadow, local color, accent), the perspective guides, and the export preset. The canvas is otherwise blank.",
    allow: "Files, layers, palettes, scene stubs, CI that fails when a card has no cost.",
    refuse: "Pixels that pretend to be a character. Gameplay you have not played.",
    tools: "Cursor or a CLI agent. Krita MCP (dcc-mcp-krita or Paintbridge) on localhost.",
  },
  {
    id: "pattern",
    name: "A pattern you designed",
    coding:
      "You wrote the effect interface and three examples. The agent adds the next effects in that shape, and you review the diff the way you would review a teammate.",
    art: "You drew the line art and a mask. The diffusion plugin inpaints only the mask, guided by ControlNet on your lines and by a style board of your own paintings. You paint over anything that breaks the silhouette.",
    allow: "Inpainting, region prompts, a pose mannequin in Blender that you draw on top of.",
    refuse: "A new character from a text prompt. A style LoRA trained on someone else’s portfolio.",
    tools: "Krita AI Diffusion with ComfyUI. Blender Lab MCP as a mannequin, Blender 5.1+.",
  },
  {
    id: "draft",
    name: "A draft you will edit",
    coding:
      "You describe a foundry report: marginal win rate, a budget residual, a seed that fails two archetypes. The agent drafts the script. You change the metric if it is measuring the wrong thing.",
    art: "From your sketch and your style bible, the tool proposes four thumbs. You pick one, keep it on a layer under your own paint, and repaint until you could redraw it without the layer.",
    allow: "Alternatives, overnight batch exports, a Godot MCP pass that wires scenes you already named.",
    refuse: "Merging a draft you cannot explain. Shipping a layer you cannot redraw.",
    tools: "The same stack, plus a written style bible: palette, line weight, lighting, forbidden tropes.",
  },
  {
    id: "own",
    name: "You still own the merge",
    coding:
      "The combat rules, the probability the player is shown, and the decision to cut a card stay with you. An agent does not get to invent the fantasy and the numbers in the same afternoon.",
    art: "The silhouette, the face, and the final pixels stay with you. If a model license is unclear, or the pixels are mostly the model’s, they do not ship. Steam’s disclosure covers player-facing generated content. Your sketchbook can be looser than your shipping folder.",
    allow: "Help that makes a decision you already made faster.",
    refuse: "One-shot prompt-to-image as the production line. Live image generation inside the shipped game.",
    tools: "A folder convention and a CI check. Taste, which is the thing the ninety minutes a day are buying.",
  },
];

export function WorkflowLadder() {
  const [active, setActive] = useState(rungs[2].id);
  const rung = rungs.find((item) => item.id === active) ?? rungs[0];

  return (
    <div className="grid gap-4 lg:grid-cols-[14rem_minmax(0,1fr)]">
      <div className="flex gap-2 overflow-x-auto lg:flex-col">
        {rungs.map((item, index) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setActive(item.id)}
            className={cn(
              "shrink-0 rounded-lg border px-3 py-2 text-left text-sm",
              item.id === active
                ? "border-primary bg-primary text-primary-foreground"
                : "border-border bg-card hover:bg-muted",
            )}
          >
            <span className="font-mono text-[0.65rem] tracking-wider uppercase opacity-80">
              {String(index).padStart(2, "0")}
            </span>
            <span className="mt-0.5 block font-heading text-base">{item.name}</span>
          </button>
        ))}
      </div>
      <div className="rounded-xl bg-card p-5 ring-1 ring-foreground/10">
        <div className="grid gap-5 md:grid-cols-2">
          <div>
            <Badge variant="secondary">Code</Badge>
            <p className="mt-2 text-sm leading-relaxed">{rung.coding}</p>
          </div>
          <div>
            <Badge>Drawing</Badge>
            <p className="mt-2 text-sm leading-relaxed">{rung.art}</p>
          </div>
        </div>
        <dl className="mt-5 grid gap-3 text-sm leading-relaxed sm:grid-cols-3">
          <div>
            <dt className="font-mono text-[0.68rem] tracking-wider text-primary uppercase">
              Allow
            </dt>
            <dd className="mt-1">{rung.allow}</dd>
          </div>
          <div>
            <dt className="font-mono text-[0.68rem] tracking-wider text-primary uppercase">
              Refuse
            </dt>
            <dd className="mt-1">{rung.refuse}</dd>
          </div>
          <div>
            <dt className="font-mono text-[0.68rem] tracking-wider text-primary uppercase">
              Tools
            </dt>
            <dd className="mt-1">{rung.tools}</dd>
          </div>
        </dl>
      </div>
    </div>
  );
}
