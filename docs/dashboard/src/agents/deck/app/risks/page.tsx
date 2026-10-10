import type { Metadata } from "next";
import { Cite } from "@/components/cite";
import { PageIntro } from "@/components/page-intro";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";

export const metadata: Metadata = {
  title: "Risks",
  description:
    "Market, store, copyright, scope, and reputation risks for a small-team deckbuilder with adult cosmetics.",
};

const risks = [
  {
    id: "crowd",
    title: "The tag is crowded and getting more so",
    body: "Released roguelike deckbuilders on Steam went from 352 to 835 in under two years, median estimated gross fell by about half, and the top of the tag holds more of the reviews. A skin on Slay the Spire with an anime palette is the plan the supply curve punishes. Forecast, or some other one-sentence puzzle, is the response. If paper play is dull, no amount of production saves it.",
  },
  {
    id: "sequel",
    title: "Planning on a sequel’s opening week",
    body: "Three million units is Mega Crit’s number for Slay the Spire 2. Using it as a base case will make every sane milestone feel like failure. Chrono Ark’s estimated few million of Steam gross is the ambitious comp. A few tens of thousands of dollars is a plausible good year. Two hundred and forty-nine dollars is what a median Steam release looked like in one 2025 accounting. Hold all three in your head.",
  },
  {
    id: "processors",
    title: "Payment processors can move the adult shelf",
    body: "In July 2025 Steam added a rule that defers to payment processors on “certain kinds” of adult content, and games came down. itch.io deindexed NSFW pages; Stripe will not process content “designed for sexual gratification.” The mitigation is structural: Private is its own SKU, the base game does not need it, and you do not build themes the networks have already used as examples — nonconsensual sex, minors, bestiality. Re-read the rule the month you submit. Vague rules get vaguer.",
  },
  {
    id: "minors",
    title: "Ambiguous character age",
    body: "This is the risk that ends the business and, separately, the one you do not get to shrug at. Design adults. Write ages in the bible. Use adult proportions. No school uniforms, no school setting, no faces that read as children with an “18+” label pasted on. Steam has a history of acting on school-coded sexual content. Payment rules name sexual exploitation of a minor explicitly. Apple and Google will not be your appeal board.",
  },
  {
    id: "mobile",
    title: "A phone build that merely hides explicit files",
    body: "Apple’s 1.1.4 and Google Play’s sexual-content rules are content bans. A flag in a menu is not a compliance strategy. The export preset omits the folder. CI greps for it. You test by unpacking the binary, not by trusting the toggle.",
  },
  {
    id: "copyright",
    title: "Shipping prompt outputs you do not own",
    body: "The U.S. Copyright Office requires human authorship. A commercial game full of unedited generations is a catalog you may not be able to register, and a style you cannot keep consistent. Model licenses and training-data lawsuits are a second problem on top of that. Your line art, your repaint, and a license you read are the controls. Disclose player-facing generation on Steam.",
  },
  {
    id: "style",
    title: "A style model trained on other people’s work",
    body: "It is the fastest way to a picture and a bad way to learn, and it drops someone else’s authorship into your commercial product. Wait until you have dozens of your own paintings. Until then, IP-Adapter references are yours, or they are not used.",
  },
  {
    id: "scope",
    title: "Party scope on a solo calendar",
    body: "Companions multiply portraits, cards, and writing. Chrono Ark shows the ceiling of that choice and the size of the production. The avenue explorer will warn you. Believe it. One fighter finished is a game. Four fighters sketched is a folder.",
  },
  {
    id: "engine",
    title: "Building an engine, or adopting three",
    body: "Godot plus a Python foundry is already two runtimes. Unity “just in case,” plus Bevy “for the sim,” plus a web client, is how a year disappears. Pick from the explorer and delete the others from the README of the repo.",
  },
  {
    id: "reputation",
    title: "The explicit pack becomes the only marketing",
    body: "The NSFW tag’s higher median, in one 2024 scrape, will tempt a store page that leads with the Private art. That audience and the Slay the Spire audience overlap less than a pitch deck claims. Lead with the puzzle and the clothed silhouette. Let the pack be a page for adults, clearly marked, easy to ignore. A review war about bait-and-switch will outlive the launch discount.",
  },
  {
    id: "health",
    title: "The apprenticeship as a second full-time job",
    body: "Ninety minutes of drawing plus a prototype plus a job is a real week. If it is crushing, cut the illustration count before you cut sleep. Systemic frames and a few paintings still make a deckbuilder, as Balatro proved by refusing paintings entirely. You can learn to draw without promising a hundred of them.",
  },
  {
    id: "agent",
    title: "An agent that designs the silhouette and the combat on the same afternoon",
    body: "Coding agents are good at a schema you specified and dangerous at a game you have not played. Art agents are good at a masked inpaint and dangerous at a face. The ladder on the Craft page is the control. If you cannot explain the diff, it does not land.",
  },
];

export default function RisksPage() {
  return (
    <div>
      <PageIntro
        kicker="06 · Risks"
        title="The failures that are already visible from here."
        lede="Each one has a structural answer in the rest of the atlas. None of them is solved by working harder inside the wrong shape."
      />
      <Accordion defaultValue={["crowd"]} className="rounded-xl bg-card px-4 ring-1 ring-foreground/10">
        {risks.map((risk) => (
          <AccordionItem key={risk.id} value={risk.id}>
            <AccordionTrigger className="text-base">{risk.title}</AccordionTrigger>
            <AccordionContent>
              <p>{risk.body}</p>
            </AccordionContent>
          </AccordionItem>
        ))}
      </Accordion>
      <p className="mt-6 max-w-3xl text-sm leading-relaxed text-muted-foreground">
        Policy citations live on the source ledger: Steam’s 2025 processor
        rule
        <Cite id="steam-adult" />, itch.io’s NSFW update
        <Cite id="itch" />, Apple
        <Cite id="apple" />, Google Play
        <Cite id="google" />, and the Copyright Office report
        <Cite id="usco" />. Numbers for the crowd and the median are on the
        market page.
      </p>
    </div>
  );
}
