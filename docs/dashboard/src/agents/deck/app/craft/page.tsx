import type { Metadata } from "next";
import { Cite } from "@/components/cite";
import { PageIntro } from "@/components/page-intro";
import { WorkflowLadder } from "@/components/workflow-ladder";

export const metadata: Metadata = {
  title: "Craft",
  description:
    "A drawing apprenticeship and an artist-directed AI workflow for anime-style game art.",
};

const weeks = [
  {
    span: "Weeks 1–4",
    title: "Lines that go where you send them",
    body: "Drawabox-style boxes, ellipses, and perspective, plus ten-minute gestures. One brush in Krita. No color. No characters you care about. The goal is a hand that can put a box in space, because an anime head is a box you have opinions about.",
  },
  {
    span: "Weeks 5–8",
    title: "The head as construction",
    body: "Skull, jaw, eye line, then the dialect: large eyes, specific hair masses, a nose you actually placed. Work in three values. Write down the proportions you chose so they are a style, not an accident. Master studies stay in the sketchbook. Nothing traced from a living series enters the game.",
  },
  {
    span: "Weeks 9–12",
    title: "A body under the costume",
    body: "Simple volumes, hands as boxes, cloth over a cylinder rather than a symbol for a fold. Twenty studies from life or from books you own, then the same poses invented. If the costume is doing all the work, the week failed.",
  },
  {
    span: "Weeks 13–16",
    title: "Color that survives a thumbnail",
    body: "A six-color palette, written as hex in the bible. Every study also exported at 200 pixels wide. If it does not read there, it is not a card. This is the week most generative workflows skip, and it is the week the Steam capsule is won or lost.",
  },
  {
    span: "Weeks 17–20",
    title: "One person, turnaround, expressions",
    body: "Clothed silhouette, three expressions, a callout of the hands. Style bible v1: line weight, light direction, materials you will not render (no individual hair strands at card size), and the age note. This character is an adult. The note says so in a sentence a rater can read.",
  },
  {
    span: "Weeks 21–24",
    title: "Ten cards, the last six allowed a junior",
    body: "The first four illustrations are paint only. The last six may inpaint inside your line art, on your mask, from your palette. You repaint any region you could not redraw. At the end you have a production sample, not a moodboard.",
  },
];

export default function CraftPage() {
  return (
    <div>
      <PageIntro
        kicker="03 · Craft"
        title="The model is a junior in the file. You are the art director who is also the apprentice."
        lede="You already know this shape from programming. A chat window for questions. A CLI that writes the boring file. An agent that implements a pattern you designed. A draft of a feature you then edit, and do not merge if you cannot explain it. Drawing gets the same ladder. The slot machine, where a prompt returns a finished poster, is the habit this plan is here to replace."
      />

      <WorkflowLadder />

      <section className="mt-14">
        <h2 className="text-3xl">Twenty-four weeks beside the prototype</h2>
        <p className="mt-3 max-w-3xl leading-relaxed text-muted-foreground">
          Sixty to ninety minutes, five days a week. The paper prototype and
          the ugly digital loop happen in the other hours. If drawing replaces
          the game, you will have sketches and no combat. If the game replaces
          drawing, you will hire the look you meant to learn, or ship
          rectangles forever.
        </p>
        <ol className="mt-6 grid gap-3 md:grid-cols-2">
          {weeks.map((week) => (
            <li
              key={week.span}
              className="rounded-xl bg-card p-4 ring-1 ring-foreground/10"
            >
              <p className="font-mono text-[0.68rem] tracking-wider text-primary uppercase">
                {week.span}
              </p>
              <h3 className="mt-1 text-xl">{week.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                {week.body}
              </p>
            </li>
          ))}
        </ol>
      </section>

      <section className="mt-14 grid gap-8 lg:grid-cols-2">
        <div>
          <h2 className="text-3xl">Tools, in the order to adopt them</h2>
          <ol className="mt-4 flex flex-col gap-4 text-sm leading-relaxed">
            <li>
              <span className="font-heading text-lg">Krita, first and for a long time.</span>
              <span className="mt-1 block text-muted-foreground">
                Free, and it is where both the MCP adapters and Krita AI
                Diffusion live. Learn layers, selections, and two brushes
                before you install a model.
                <Cite id="krita-ai" />
                <Cite id="krita-mcp" />
              </span>
            </li>
            <li>
              <span className="font-heading text-lg">ComfyUI, local, as a backend.</span>
              <span className="mt-1 block text-muted-foreground">
                ControlNet on your line art, IP-Adapter on your own paintings,
                regional prompts tied to layers, inpaint inside a mask. Custom
                graphs run from Krita so you are not tabbing into a node
                playground to finish a card. Adult studies stay on your
                machine.
              </span>
            </li>
            <li>
              <span className="font-heading text-lg">Blender 5.1, as a mannequin.</span>
              <span className="mt-1 block text-muted-foreground">
                Block a pose or a prop through Blender’s own MCP server, render
                a simple pass, and draw over it. A toon-shaded 3D cast is a
                second job. Take it only if a teammate already does it.
                <Cite id="blender-mcp" />
              </span>
            </li>
            <li>
              <span className="font-heading text-lg">Clip Studio Paint, when the brush is the bottleneck.</span>
              <span className="mt-1 block text-muted-foreground">
                It is the industry pencil for a reason. Switch when Krita’s
                brush engine is what slows a line you otherwise understand.
                Keep Krita in the pipeline for the diffusion and MCP steps
                until those exist, equally well, in the other app.
              </span>
            </li>
          </ol>
        </div>
        <div>
          <h2 className="text-3xl">One card, from bible to export</h2>
          <ol className="mt-4 flex list-decimal flex-col gap-2 pl-5 text-sm leading-relaxed text-muted-foreground">
            <li>Write the card’s fantasy in one sentence. The picture serves that sentence.</li>
            <li>Thumbnail three compositions at the real aspect ratio. Pick with the silhouette test: fill it black. If you cannot tell the action, redraw.</li>
            <li>Line art on its own layer. Construction layers stay hidden, not deleted.</li>
            <li>Flat local color from the six-color bible. No gradients yet.</li>
            <li>Only now, if you want help: mask a region, run a controlled inpaint, set the result under your paint layer.</li>
            <li>Paint the accents and the face yourself. The face is not a region you delegate.</li>
            <li>Export a PNG, a 200px proof, and keep the .kra. The foundry does not need the layered file. You do, next month, when the sleeve changes.</li>
            <li>Private-grade variants are extra layers or a second file, never the only file. The Wardrobe export is the one mobile will see.</li>
          </ol>
        </div>
      </section>

      <section className="mt-14 max-w-3xl">
        <h2 className="text-3xl">Copyright, licenses, and the Steam form</h2>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          In the United States, the Copyright Office’s January 2025 report is
          plain: prompts alone do not make you the author. Human expressive
          input, creative arrangement, and creative modification can be
          protected. Material that is just the model’s output is not.
          <Cite id="usco" /> A pipeline where your drawing is the spine — line,
          composition, the repaint — is how you stay on the protected side of
          that line. It is also how you learn. A folder of prompts is neither.
        </p>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          Separately, each checkpoint, LoRA, and tool has a license. Read it
          before a pixel ships. Do not train on a living artist, a studio’s
          frames, or a series you do not own. A style LoRA waits until you have
          a few dozen paintings that are yours. Steam’s disclosure, clarified
          in January 2026, is about content players consume, not about the
          coding assistant that wrote a serializer. If generated pixels ship,
          say so. Live image generation inside the game adds a guardrail
          obligation and fights the balance foundry. Leave it out.
          <Cite id="steam-ai" />
        </p>
        <p className="mt-3 leading-relaxed text-muted-foreground">
          This is a production rule, not a legal opinion. If the explicit pack
          is commercially important, have a lawyer read the model licenses and
          the store policies in the year you ship, not the year you started.
        </p>
      </section>
    </div>
  );
}
