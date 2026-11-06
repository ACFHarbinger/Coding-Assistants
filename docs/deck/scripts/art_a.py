"""Anime art production, part A: opening, 01 Direction, 02 Model, 03 Pipeline, 04 Control."""
import glob
import json

from pptx.enum.chart import XL_CHART_TYPE

from kit import GAME, acard, mono, model_lock, pic, style, workflow
from lib import AMBER, CARD, LINE, MUTED, ROSE, TEAL, TXT, VIOLET, arr, box, chart, node, poly, table, text

DI, MO, PI, CO = "01 / DIRECTION", "02 / MODEL", "03 / PIPELINE", "04 / CONTROL"

SECTIONS = [
    (DI, "Art bible, palette and readability"),
    (MO, "Pinned weights and prompt assembly"),
    (PI, "Stages, sizes, cost and memory"),
    (CO, "Structure, reference and consistency"),
    ("05 / REPAIR", "Detailers, inpainting and upscaling"),
    ("06 / STUDIO", "Krita, cel shading and paintover"),
    ("07 / LORA", "Gated datasets and adoption"),
    ("08 / AGENTS", "Review desk, local LLMs and MCP"),
    ("09 / REVIEW", "Rubrics, budgets and exercises"),
]


def seg_input(wf, seg, nodename, key):
    return workflow(wf)["segments"][seg]["nodes"][nodename]["inputs"][key]


def prompts():
    out = []
    for f in sorted(glob.glob(str(GAME / "tools/art/comfyui/prompts/**/*.json"), recursive=True)):
        if "/_" not in f:
            out.append(json.loads(open(f).read()))
    return out


def build(D):
    st = style()
    P = prompts()
    base = {p["workflow"]: (p["width"], p["height"], p.get("ship_width"), p.get("ship_height")) for p in P}
    steps0, cfg0 = P[0]["steps"], P[0]["cfg"]
    sampler0, sched0 = P[0]["sampler"], P[0]["scheduler"]
    r_scale = seg_input("card_art", "refine", "up", "scale_by")
    r_steps = seg_input("card_art", "refine", "resample", "steps")
    r_den = seg_input("card_art", "refine", "resample", "denoise")

    # ================================================================ opening
    s = D.opening("Anime art production", "Rogue Play • artist-led pipelines on the pinned Illustrious XL v2.0 stack", notes=(
        "Anime-only course for Project Rogue Play. Every figure that quotes a size, step count or setting is read from the "
        "repository at build time (workflows, prompts, models.lock.json). Illustrations are anime teaching images "
        "allow-listed in docs/deck/assets/manifest.json: AI-generated artwork from the Project Dark Star CV deck, not Rogue "
        "Play characters and not approved art. No realistic images. Content is T0; all characters are adults. Generation "
        "is the owner's run; no inference was executed for this deck."), refs=("AP", "I"))
    acard(s, 0.6, 2.35, 5.7, 1.95, "Build a repeatable process", "Art bible as checkable constraints\nPinned weights, staged ComfyUI graphs\nHuman paintover owns acceptance")
    acard(s, 0.6, 4.45, 5.7, 1.95, "Leave with", "Pipeline numbers from this repo\nRepair and cel-shading recipes\nA bounded agent loop for the desk", accent=AMBER)
    pic(s, "anime_lineart", 6.6, 2.35, 2.95, 3.7, label="Line art")
    pic(s, "anime_color", 9.8, 2.35, 2.95, 3.7, label="Colour (teaching image)")
    text(s, 9.45, 3.95, 0.4, 0.4, "→", size=22, color=TEAL, bold=True)

    D.agenda_slide("Nine sections, one owner-run pipeline", "Sections 01–05 follow a single asset; 06–09 are studio practice",
                   "Read 01–05 in order the first time; they follow one card from brief to shipped PNG. Visual-lab slides "
                   "(amber kicker) carry diagrams, tables or computed charts.")

    s = D.opening("Who runs what in this repository", "Generation and approval are the owner's; tools prepare and check", notes=(
        "Summarised from docs/design/art_pipeline_v0.md and the AGENTS.md boundaries. Agents prepare prompts, validate "
        "locks and run dry-runs; the owner starts ComfyUI, runs run_batch.py and approves images on the desk. A model never "
        "approves an image. Nothing writes into game/ except the owner's reviewed copy and the matching manifest entry."))
    lanes = [("Owner", AMBER, ["Start ComfyUI", "run_batch.py --only", "Score 1–5 on desk", "Keep / reject"]),
             ("Tools", TEAL, ["--dry-run: hashes", "Assemble staged graph", "provenance.jsonl row", "T0 prompt screen"]),
             ("Agents", VIOLET, ["Draft prompts / captions", "Contact sheets", "Flag drift", "Never approve"])]
    for r, (who, c, items) in enumerate(lanes):
        y = 2.35 + r * 1.42
        box(s, 0.6, y, 12.15, 1.25, fill=CARD, line=LINE, rounded=False)
        box(s, 0.6, y, 0.08, 1.25, fill=c, line=None, rounded=False)
        text(s, 0.85, y + 0.45, 1.6, 0.35, who, size=15, color=c, bold=True)
        for j, t in enumerate(items):
            node(s, 2.5 + j * 2.6, y + 0.22, 2.35, 0.8, t, kind={AMBER: "amber", TEAL: "teal", VIOLET: "violet"}[c], size=12.5)
            if j < 3:
                arr(s, 4.85 + j * 2.6, y + 0.62, 5.1 + j * 2.6, y + 0.62, color=MUTED, w=1.25)

    # ================================================================ 01 / DIRECTION
    s = D.slide(DI, "The art bible is a set of checkable constraints", "Decode the shared style prefix into review questions", notes=(
        "The positive prefix and negative block are read from game/tools/art/comfyui/prompts/_style.json and prepended or "
        "appended to every prompt by run_batch.py. Each phrase becomes a review question: if a reviewer cannot check it by "
        "looking at the image, it is not yet a constraint."), refs=("AP",), lab=True)
    box(s, 0.6, 2.3, 12.15, 1.1, fill="0B1220", line=LINE)
    mono(s, 0.8, 2.38, 11.8, 1.0, [st["positive_prefix"]], size=11)
    table(s, 0.6, 3.6, 12.15, [3.2, 4.4, 4.55], [
        ["Prefix phrase", "Constraint", "Review question"],
        ["clean crisp line art", "Contour quality", "Are lines continuous, without wobble or doubling?"],
        ["cel shaded", "Two or three flat shadow values", "Are shadows hard-edged shapes, not airbrush?"],
        ["deep indigo night palette, paper white accents", "Shared value structure", "Does it sit with the other cards in grayscale?"],
        ["one clear accent color", "Single focal hue", "Is there exactly one saturated accent?"],
        ["no text, no border, no watermark", "UI owns lettering and frames", "Any glyphs, frames or signatures?"],
    ], rowh=0.5, size=11.5, hsize=10.5)

    s = D.slide(DI, "Name colours in words, not hex codes", "A fix from the first style sample (RP-12F)", notes=(
        "The pipeline doc records that 'high contrast' and raw hex codes crushed and posterised the palette in the first "
        "style sample; the style prefix now names colours in words. The swatches below are this deck's palette, used to "
        "illustrate the value structure, not a replacement for the art bible's palette."), refs=("AP",), lab=True)
    sw = [("deep indigo night", "111827"), ("midnight panel", "202B40"), ("slate line", "34445F"), ("paper white", "EDF3FF"),
          ("accent: teal", "65D8D0"), ("accent: gold", "F5CA76"), ("accent: rose", "EC91BB")]
    for j, (n, c) in enumerate(sw):
        x = 0.6 + j * 1.75
        box(s, x, 2.35, 1.6, 1.3, fill=c, line=LINE, rounded=False)
        text(s, x, 3.72, 1.6, 0.5, n, size=11.5, color=TXT, align="c")
    acard(s, 0.6, 4.5, 4.0, 2.05, "Before", "“high contrast” plus raw hex colour codes\n→ crushed and posterised palette", accent=ROSE, bs=12.5)
    acard(s, 4.75, 4.5, 4.0, 2.05, "After", "“deep indigo night palette with paper white accents and one clear accent color”", bs=12.5)
    acard(s, 8.9, 4.5, 3.85, 2.05, "Rule", "Describe value and mood in words; check hex values in the editor afterwards", accent=AMBER, bs=12.5)

    s = D.slide(DI, "The anime contract: contour, fill, proportion", "Judge abstraction quality, not photographic detail", notes=(
        "Teaching images from the allow-listed set (AI-generated, Dark Star CV deck): line art and its colour rendition. Anime "
        "quality is intentional abstraction: confident contours with weight variation, flat fills with designed shadow "
        "shapes, and deliberate proportions. Photographic texture (pores, noise, specular skin) is a defect here, and the "
        "negative block already rejects 'photorealistic, 3d render'."), refs=("I", "A"))
    pic(s, "anime_lineart", 0.6, 2.3, 3.4, 4.25, label="Contour: weight varies with form")
    pic(s, "anime_color", 4.25, 2.3, 3.4, 4.25, label="Fill: flat base + designed shadows")
    acard(s, 7.95, 2.3, 4.8, 1.3, "Contour", "Continuous, tapered, heavier on the outer silhouette", bs=12.5)
    acard(s, 7.95, 3.75, 4.8, 1.3, "Fill", "Flat bases, hard-edged cel shadows, one rim light", accent=AMBER, bs=12.5)
    acard(s, 7.95, 5.2, 4.8, 1.35, "Proportion", "Stylised but consistent; clearly adult builds", accent=VIOLET, bs=12.5)

    s = D.slide(DI, "Readability is decided at game size", "Downsampling removes detail first and silhouette last", notes=(
        "Allow-listed teaching image (AI-generated): the same character at full resolution, on a coarse grid, and after "
        "aggressive downsampling. A card ships at 360 × 576 and is displayed smaller still in hand. If the pose and accent "
        "colour do not read in the right-hand version, adding detail will not help; change the silhouette."), lab=True)
    pic(s, "resolution_grid", 0.6, 2.3, 12.15, 3.4)
    acard(s, 0.6, 5.85, 12.15, 0.75, "Thumbnail test", "Review every candidate at 25% of ship size before judging detail", accent=AMBER, bs=12.5, hs=11)

    s = D.slide(DI, "Every character is an adult — by design, not by prompt", "T0 and the adult rule are checked in the design and the image",
                notes=("From the pipeline doc: all prototype assets are T0 (no nudity, no sexual content) and every character is "
                       "an adult; every character prompt states adult. The negative block below is read from _style.json. Prompts "
                       "are not proof: review proportions, face, context and styling in every image, and rework any design a "
                       "reviewer reads as possibly under 18."), refs=("AP",))
    box(s, 0.6, 2.3, 5.6, 2.2, fill="0B1220", line=LINE)
    mono(s, 0.8, 2.4, 5.3, 2.0, [st["negative_block"]], size=11)
    text(s, 0.6, 4.6, 5.6, 0.3, "Negative block from _style.json (applied to every prompt)", size=10.5, color=MUTED)
    table(s, 6.5, 2.3, 6.25, [1.8, 4.45], [
        ["Signal", "Design for"],
        ["Proportions", "Adult head-to-body ratio and build"],
        ["Face", "Adult structure, not childlike features"],
        ["Context", "Adult settings, roles, possessions"],
        ["Styling", "Adult clothing, hair, accessories"],
        ["Set", "Same adult read in every pose"],
    ], rowh=0.45, size=12.5)
    acard(s, 0.6, 5.15, 12.15, 1.4, "Rule", "Any reviewer doubt fails the design — rework it rather than argue it. The desk writes a "
          "training manifest only after the owner confirms the kept images are of adults.", accent=ROSE, bs=12.5)

    # ================================================================ 02 / MODEL
    lock = model_lock()["models"]
    s = D.slide(MO, "The pinned model store", "Computed from models.lock.json: every weight file, its size and licence", notes=(
        "Sizes and licences are read from game/tools/art/comfyui/models.lock.json at build time (decimal GB). Every sha256 is "
        "verified by run_batch.py --dry-run --models-root; a mismatch fails the run. ControlNet and IP-Adapter (with its CLIP "
        "vision encoder) are optional stages that default off. Illustrious XL v2.0 is the owner-pinned checkpoint."),
                refs=("I", "V", "AP"), lab=True)
    items = sorted(((k.split("/")[-1].split(".")[0][:26], v["size"] / 1e9, v.get("license", "?")) for k, v in lock.items()), key=lambda t: t[1])
    chart(s, XL_CHART_TYPE.BAR_CLUSTERED, 0.6, 2.25, 7.6, 4.4, cats=[i[0] for i in items], series=[("GB", tuple(round(i[1], 2) for i in items))],
          colors=[TEAL], labels=True, lblfmt="0.00", numfmt="0", gap=40)
    total = sum(v["size"] for v in lock.values()) / 1e9
    acard(s, 8.5, 2.3, 4.25, 1.6, "Store total", f"{total:.1f} GB across {len(lock)} files", bs=15)
    lic = sorted({v.get("license", "?") for v in lock.values()})
    acard(s, 8.5, 4.05, 4.25, 2.55, "Licences in the lock", "\n".join(lic), accent=AMBER, bs=11.5)

    s = D.slide(MO, "Keep the pinned checkpoint as the baseline", "Illustrious XL v2.0 is the owner's choice; Animagine is a comparison",
                notes=("Local evidence: docs/design/art_pipeline_v0.md and models.lock.json (owner decision 2026-10-14). The hosted "
                       "repo's main branch carries the v2.0-STABLE checkpoint the card describes. A comparison candidate such as "
                       "Animagine XL 4.0 needs its own tag dialect and prompts; it should never silently replace production weights. "
                       "Model-card labels do not prove local file identity: the sha256 does."), refs=("I", "A"))
    table(s, 0.6, 2.3, 12.15, [2.6, 4.6, 4.95], [
        ["", "Illustrious XL v2.0 (pinned)", "Animagine XL 4.0 (comparison only)"],
        ["Family", "SDXL fine-tune, anime", "SDXL fine-tune, anime"],
        ["Role here", "Every workflow's checkpoint", "Side-by-side test on the same briefs"],
        ["Prompting", "_style.json prefix + subject", "Its card's tag order and quality tags"],
        ["Identity", "sha256 in models.lock.json", "Would need its own lock entry"],
        ["Switch rule", "Owner decision only", "Never replaces weights silently"],
    ], rowh=0.6, size=12.5)
    text(s, 0.6, 6.15, 12.1, 0.35, "LoRAs, controls and VAE must match the SDXL family; a lock entry is required before any file is used.",
         size=12.5, color=AMBER)

    s = D.slide(MO, "How run_batch.py assembles a prompt", "Shared style + per-asset subject + workflow blocks", notes=(
        "run_batch.py prepends the style prefix (and a LoRA trigger when the LoRA stage is on), appends the shared T0 "
        "negative block and the file's negative_extra, and adds workflow-level blocks such as the sprite 'single figure' "
        "positive and 'sprite sheet' negative. Every ${…} token is substituted, and the runner refuses a graph if any '${' "
        "remains (RP-12F fix)."), refs=("AP",), lab=True)
    parts = [("LoRA trigger", "dim", "if lora stage on"), ("_style.json positive prefix", "teal", "line, cel, palette, no text"),
             ("Workflow positive block", "violet", "sprites: solo, single character"), ("Prompt file: positive", "amber", "the asset's subject")]
    for j, (t, k, sub) in enumerate(parts):
        node(s, 0.6, 2.3 + j * 0.78, 5.3, 0.65, t, kind=k, size=13, sub=sub)
    node(s, 6.6, 3.0, 2.0, 1.0, "positive\nconditioning", kind="solid", size=13)
    poly(s, [(5.9, 3.5), (6.6, 3.5)], color=TEAL, w=2)
    negs = [("_style.json negative block", "rose", "T0 + quality"), ("Workflow negative block", "violet", "sprites: no sheets"),
            ("Prompt file: negative_extra", "amber", "asset-specific")]
    for j, (t, k, sub) in enumerate(negs):
        node(s, 9.0, 2.3 + j * 0.78, 3.75, 0.65, t, kind=k, size=12.5, sub=sub)
    node(s, 9.0, 4.75, 3.75, 0.8, "negative conditioning", kind="rose", size=13)
    arr(s, 10.87, 4.6, 10.87, 4.75, color=ROSE, w=2)
    acard(s, 0.6, 5.55, 8.0, 1.0, "Guard", "Any unreplaced ${…} token → the runner refuses the graph", accent=ROSE, bs=12.5, hs=11)

    s = D.slide(MO, "A prompt file is versioned data", "Seed, sampler, sizes and target are pinned per asset", notes=(
        f"Real prompt file from game/tools/art/comfyui/prompts (read at build time). {len(P)} prompt files are present, "
        "including the 24 character-1 concept references. Re-running run_batch.py --only <asset_id> reproduces an image while "
        "the locks are unchanged (same ComfyUI version, workflow and node commits)."), refs=("AP",), lab=True)
    ex = next(p for p in P if p["workflow"] == "card_art")
    keys = ["asset_id", "workflow", "seed", "sampler", "scheduler", "steps", "cfg", "width", "height", "ship_width", "ship_height", "target"]
    box(s, 0.6, 2.3, 7.0, 4.25, fill="0B1220", line=LINE)
    mono(s, 0.8, 2.42, 6.7, 4.1, ["{"] + [f'  "{k}": {json.dumps(ex[k])},' for k in keys if k in ex] + ['  "positive": "…"', "}"], size=11.5)
    counts = {}
    for p in P:
        counts[p["workflow"]] = counts.get(p["workflow"], 0) + 1
    table(s, 7.9, 2.3, 4.85, [2.6, 1.0, 1.25], [["Workflow", "Files", "Base"]] +
          [[w, str(n), f"{base[w][0]}×{base[w][1]}"] for w, n in sorted(counts.items())], rowh=0.55, size=12)
    acard(s, 7.9, 5.25, 4.85, 1.3, "Reproduce", "run_batch.py --only <asset_id>", accent=AMBER, bs=12.5)

    # ================================================================ 03 / PIPELINE
    s = D.slide(PI, "The staged chain: eleven segments, four required", "Each workflow toggles the optional segments per asset type",
                notes=("Segments and defaults are read from the four workflow JSON files (rp-comfy-segments@1). base, sample, "
                       "decode and ship are required; the others can be bypassed per prompt via 'stages'. LoRA, IP-Adapter and "
                       "ControlNet default off; refine and upscale default on; face/hand detailers default on for characters "
                       "and sprites; background removal exists only in the sprite workflow."), refs=("AP", "C"), lab=True)
    wfs = ["card_art", "character_card", "enemy_sprite", "background"]
    pipe = workflow("enemy_sprite")["pipeline"]
    rows = [["Segment"] + wfs]
    for seg in pipe:
        row = [seg]
        for w in wfs:
            d = workflow(w)
            if seg not in d["pipeline"]:
                row.append(("—", MUTED))
            elif d["segments"][seg].get("required"):
                row.append(("required", TEAL))
            else:
                on = d.get("stage_defaults", {}).get(seg, True)
                row.append(("on", AMBER) if on else ("off", MUTED))
        rows.append(row)
    table(s, 0.6, 2.25, 12.15, [2.4, 2.4, 2.45, 2.45, 2.45], rows, rowh=0.355, size=11, hsize=10)

    s = D.slide(PI, "Resolution path: where the pixels go", "Computed from prompts and workflows: base → refine → ×4 upscale → ship",
                notes=(f"Base sizes and ship sizes come from the prompt files; refine scale ({r_scale}×) from the refine segment; "
                       "×4 from RealESRGAN_x4plus. Card: 832×1344 base, 1248×2016 after refine, 4992×8064 after upscale, shipped "
                       "360×576. The ship stage saves only the downscaled image, so the upscaled pixels are discarded after "
                       "lanczos downscaling. Whether the ×4 stage improves the shipped card enough to justify its time is an "
                       "owner experiment, not a recommendation to change the workflow."), refs=("AP", "ES"), lab=True)
    cats = ["base", f"refine ×{r_scale}", "Real-ESRGAN ×4", "shipped"]
    def path(w):
        bw, bh, sw_, sh_ = base[w]
        return (bw * bh / 1e6, (bw * r_scale) * (bh * r_scale) / 1e6, (bw * r_scale * 4) * (bh * r_scale * 4) / 1e6, sw_ * sh_ / 1e6)
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 2.25, 7.8, 4.4, cats=cats,
          series=[("card / character / sprite", tuple(round(v, 2) for v in path("card_art"))), ("background", tuple(round(v, 2) for v in path("background")))],
          colors=[TEAL, AMBER], labels=True, lblfmt="0.0#", log=True, yt="megapixels (log)", gap=60)
    cw = base["card_art"]
    acard(s, 8.7, 2.3, 4.05, 2.1, "Card ratio", f"Shipped {cw[2]}×{cw[3]} is {cw[0] / cw[2]:.2f}× smaller than base and "
          f"{cw[0] * r_scale * 4 / cw[2]:.1f}× smaller than the upscale", bs=12.5)
    acard(s, 8.7, 4.55, 4.05, 2.05, "Owner question", "A/B the ×4 stage at ship size: shipped quality vs minutes per asset", accent=AMBER, bs=12.5)

    fd_g = seg_input("character_card", "face_detail", "detail", "max_size")
    hd_g = seg_input("character_card", "hand_detail", "detail", "max_size")
    fd_st = seg_input("character_card", "face_detail", "detail", "steps")
    s = D.slide(PI, "Where the sampling work happens", "Computed lower bound: evaluations × megapixels per stage (character card)",
                notes=(f"Evaluations = steps × 2 (CFG > 1 runs conditional and unconditional passes). Base: {steps0} steps at "
                       f"{base['character_card'][0]}×{base['character_card'][1]}. Refine: {r_steps} steps at {r_scale}× (ComfyUI "
                       f"runs all {r_steps} steps for denoise {r_den}). Detailers: {fd_st} steps on crops up to {fd_g}² (face) and "
                       f"{hd_g}² (hand); real crops are often smaller. Cost grows faster than linearly with pixels because of "
                       "attention, so the refine bar understates its share."), refs=("CFG", "C", "AP"), lab=True)
    bw, bh = base["character_card"][:2]
    work = [("base", steps0 * 2 * bw * bh / 1e6), ("refine", r_steps * 2 * bw * bh * r_scale ** 2 / 1e6),
            ("face detail (max)", fd_st * 2 * fd_g ** 2 / 1e6), ("hand detail (max)", fd_st * 2 * hd_g ** 2 / 1e6)]
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 2.25, 7.8, 4.4, cats=[w[0] for w in work], series=[("evaluations × MP", tuple(round(w[1], 1) for w in work))],
          colors=[VIOLET], labels=True, lblfmt="0", numfmt="0", gap=70)
    acard(s, 8.7, 2.3, 4.05, 2.1, "Reading", "Refine outweighs the base pass\nDetailers are cheap per crop", bs=12.5)
    acard(s, 8.7, 4.55, 4.05, 2.05, "Use it", "Cut iteration time in refine first\nKeep base sweeps at native size", accent=AMBER, bs=12.5)

    s = D.slide(PI, "Sweep around the pinned defaults", f"Baseline {sampler0} + {sched0}, {steps0} steps, CFG {cfg0} — one dial at a time",
                notes=(f"Defaults read from the prompt files: {sampler0}, {sched0}, {steps0} steps, CFG {cfg0}. The grid is an "
                       "experiment design, not results. Hold seed, prompt, size and every stage toggle fixed; turn refine and "
                       "upscale off for the sweep so only the base pass varies, then validate the chosen cell on four new seeds."),
                refs=("C", "I"), lab=True)
    for c, cfg in enumerate([cfg0 - 1.5, cfg0, cfg0 + 1.5]):
        node(s, 3.0 + c * 2.65, 2.3, 2.45, 0.45, f"CFG {cfg:g}", kind="solid", size=13)
        for r, stp in enumerate([steps0 - 8, steps0, steps0 + 8]):
            if c == 0:
                node(s, 1.4, 2.95 + r * 0.95, 1.4, 0.75, f"{stp} steps", kind="asolid", size=13)
            node(s, 3.0 + c * 2.65, 2.95 + r * 0.95, 2.45, 0.75, "baseline" if (stp, cfg) == (steps0, cfg0) else f"render {r * 3 + c + 1}",
                 kind="teal" if (stp, cfg) == (steps0, cfg0) else "dim", size=12, sub=f"{stp * 2} evaluations")
    arr(s, 11.0, 3.95, 11.6, 3.95, color=TEAL, w=2)
    node(s, 11.6, 3.45, 1.15, 1.0, "4 new seeds", kind="teal", size=12)
    text(s, 0.6, 6.0, 12, 0.5, "Fixed: seed • prompt • size • stages off except base.   Varied: steps and CFG only.", size=13, color=AMBER)

    s = D.slide(PI, "Refine in pixel space, not with a nearest-neighbour latent", "Lesson from the first style sample (RP-12F)",
                notes=(f"Read from the refine segment: VAEDecode → ImageScaleBy lanczos ×{r_scale} → VAEEncode → KSampler "
                       f"{r_steps} steps at denoise {r_den}. The old LatentUpscaleBy nearest-exact path produced blocky noise; an "
                       "offline test now fails if any workflow contains LatentUpscaleBy."), refs=("AP", "C"), lab=True)
    text(s, 0.6, 2.3, 5.9, 0.3, "Old path (removed)", size=13, color=ROSE, bold=True)
    for j, t in enumerate(["LatentUpscaleBy nearest-exact", f"KSampler denoise {r_den}", "blocky noise"]):
        node(s, 0.6, 2.75 + j * 0.95, 5.6, 0.7, t, kind="rose" if j == 2 else "dim", size=13)
        if j < 2:
            arr(s, 3.4, 3.45 + j * 0.95, 3.4, 3.7 + j * 0.95, color=MUTED)
    text(s, 6.85, 2.3, 5.9, 0.3, "Current path", size=13, color=TEAL, bold=True)
    for j, t in enumerate(["VAEDecode → pixels", f"ImageScaleBy lanczos ×{r_scale}", "VAEEncode → latent", f"KSampler {r_steps} steps, denoise {r_den}"]):
        node(s, 6.85, 2.75 + j * 0.85, 5.9, 0.65, t, kind="teal" if j == 3 else "dim", size=13)
        if j < 3:
            arr(s, 9.8, 3.4 + j * 0.85, 9.8, 3.6 + j * 0.85, color=MUTED)
    acard(s, 0.6, 5.75, 5.6, 0.85, "Guard", "Offline test fails on LatentUpscaleBy", accent=ROSE, bs=12.5, hs=11)

    s = D.slide(PI, "Denoise is a step budget", f"Computed for the refine pass: ComfyUI runs {r_steps} of a ⌊{r_steps}/{r_den}⌋-step schedule",
                notes=(f"ComfyUI's KSampler builds a schedule of int(steps ÷ denoise) steps and runs the last 'steps' of it. For "
                       f"refine ({r_steps} steps, denoise {r_den}) that is the last {r_steps} of {int(r_steps / r_den)}. The detailers "
                       f"({fd_st} steps, denoise 0.35) run the last {fd_st} of {int(fd_st / 0.35)}. Lower denoise starts closer to the "
                       "input and preserves more line work."), refs=("C", "SE"), lab=True)
    dens = [0.25, 0.35, 0.4, 0.5, 0.65]
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 2.25, 7.8, 4.4, cats=[f"{d:g}" for d in dens],
          series=[("schedule length", tuple(int(r_steps / d) for d in dens)), ("steps executed", tuple(r_steps for _ in dens))],
          colors=[MUTED, TEAL], labels=True, lblfmt="0", numfmt="0", xt=f"denoise ({r_steps} steps requested)", gap=60)
    acard(s, 8.7, 2.3, 4.05, 2.1, "In this repo", f"refine: {r_den}\ndetailers: 0.35", bs=13)
    acard(s, 8.7, 4.55, 4.05, 2.05, "Anime rule", "Lower denoise keeps contours\nHigher denoise redraws them", accent=AMBER, bs=12.5)

    s = D.slide(PI, "Memory: one job at a time on one 3090", "Peak estimates quoted from the pipeline doc, not re-measured here",
                notes=("Values quoted from docs/design/art_pipeline_v0.md 'VRAM notes (one RTX 3090, 24 GB)'. Base pass ≈ 11–13 GB "
                       "peak (midpoint charted); detailers ~1 GB each; Real-ESRGAN ×4 ~4 GB transient; background removal <1 GB "
                       "(charted as 1); the whole chain peaks around 18 GB. The doc's rule: never run a second job in parallel. The "
                       "27B local LLM preset needs both GPUs and stays down while ComfyUI runs."), refs=("AP",), lab=True)
    chart(s, XL_CHART_TYPE.BAR_CLUSTERED, 0.6, 2.25, 7.8, 4.4, cats=["bg removal", "each detailer", "Real-ESRGAN ×4", "base pass", "chain peak"],
          series=[("GB (doc estimate)", (1, 1, 4, 12, 18))], colors=[AMBER], labels=True, lblfmt="0", numfmt="0", ymin=0, ymax=24, gap=45)
    acard(s, 8.7, 2.3, 4.05, 2.1, "Budget", "24 GB card • ~18 GB chain peak\n→ batch 1, one job", bs=12.5)
    acard(s, 8.7, 4.55, 4.05, 2.05, "Do not", "Run two jobs in parallel\nStart the 27B LLM preset alongside", accent=ROSE, bs=12.5)

    s = D.slide(PI, "Reproducibility is three locks and a log", "Every run appends a provenance row", notes=(
        "models.lock.json pins weights by sha256; custom_nodes.lock.json pins node packs by commit; the workflow and prompt "
        "files pin the graph and per-asset settings. run_batch.py appends asset id, prompt and workflow hashes, model hashes, "
        "seed and outputs to provenance.jsonl. The manifest entry in game/data/assets/manifest.json is added after "
        "generation, with the .import sidecar committed alongside the PNG."), refs=("AP",), lab=True)
    for j, (t, sub, k) in enumerate([("models.lock.json", "sha256 per weight", "teal"), ("custom_nodes.lock.json", "repo + commit", "teal"),
                                     ("workflow + prompt JSON", "graph + per-asset settings", "teal")]):
        node(s, 0.6, 2.35 + j * 1.05, 3.6, 0.85, t, kind=k, size=13.5, sub=sub)
        arr(s, 4.2, 2.77 + j * 1.05, 5.0, 3.82, color=MUTED, w=1.25)
    node(s, 5.0, 3.35, 2.6, 0.95, "run_batch.py", kind="solid", size=14, sub="--dry-run first")
    arr(s, 7.6, 3.82, 8.3, 3.82, color=MUTED, w=1.5)
    box(s, 8.3, 2.35, 4.45, 3.0, fill="0B1220", line=LINE)
    mono(s, 8.45, 2.45, 4.2, 2.9, ["provenance.jsonl row:", "  asset_id", "  prompt_sha256", "  workflow_sha256", "  models{…sha256}",
                                    "  seed", "  outputs[…]"], size=12)
    acard(s, 0.6, 5.65, 12.15, 0.95, "Then", "Register in manifest.json (status placeholder, origin + provenance) • commit the PNG with its .import sidecar",
          accent=AMBER, bs=12.5, hs=11)

    # ================================================================ 04 / CONTROL
    ip_w = seg_input("card_art", "ipadapter", "apply", "weight")
    cn_s = seg_input("card_art", "controlnet", "pos_apply", "strength")
    lo = seg_input("card_art", "controlnet", "canny", "low_threshold")
    hi = seg_input("card_art", "controlnet", "canny", "high_threshold")
    s = D.slide(CO, "Assign each constraint one control", "Structure and appearance are different jobs", notes=(
        f"Allow-listed teaching image (AI-generated): a structural drawing and an appearance reference. In this repo the "
        f"ControlNet stage is canny (thresholds {lo}/{hi}, strength {cn_s}) and the IP-Adapter stage applies weight {ip_w}; "
        "both are authored and default off pending the owner's decision. Canny on a clean line drawing is a good fit for "
        "anime silhouettes; on a busy painted reference it locks unwanted texture."), refs=("CN", "IP", "AP"))
    pic(s, "structure_vs_appearance", 0.6, 2.3, 6.0, 3.0, label="Structure (drawing) vs appearance (reference)")
    table(s, 6.9, 2.3, 5.85, [1.9, 2.0, 1.95], [
        ["Constraint", "Repo stage", "Setting"],
        ["Silhouette", "ControlNet canny", f"strength {cn_s}"],
        ["Look / palette", "IP-Adapter", f"weight {ip_w}"],
        ["Identity", "LoRA (future)", "after the gate"],
        ["Default", "both off", "owner decides"],
    ], rowh=0.55, size=12.5)
    acard(s, 0.6, 5.75, 12.15, 0.85, "Order", "Get the drawing right → add canny → add reference → only then consider a LoRA", accent=AMBER, bs=12.5, hs=11)

    s = D.slide(CO, "Canny on line art: thresholds decide what survives", f"Repo settings: low {lo}, high {hi} on a 0–1 scale",
                notes=("Canny keeps edges whose gradient exceeds the high threshold and the connected edges above the low one. On "
                       "clean anime line art almost every stroke survives, which is what you want for silhouettes. On painted or "
                       "textured references, lower thresholds pass hatching and noise into the control. Feed the control a "
                       "cleaned line layer exported from the painting, not the coloured image."), refs=("CN",), lab=True)
    pic(s, "anime_lineart", 0.6, 2.3, 3.6, 4.25, label="Ideal canny input: clean lines")
    table(s, 4.5, 2.3, 8.25, [2.4, 2.9, 2.95], [
        ["Input", "What canny keeps", "Result"],
        ["Clean line layer", "Every intended contour", "Silhouette locked"],
        ["Flat-colour image", "Fill boundaries", "Usable, loses inner lines"],
        ["Painted / textured", "Brush noise, hatching", "Texture locked in"],
        ["Low-res thumbnail", "Blocky edges", "Stair-step contours"],
    ], rowh=0.6, size=12.5)
    acard(s, 4.5, 5.45, 8.25, 1.1, "Practice", "Export the line layer at base size; check the preprocessed edge map before sampling",
          accent=AMBER, bs=12.5)

    s = D.slide(CO, "Control timing is a separate dial", "Equal strength behaves differently when active for different steps", notes=(
        "Schematic schedules, not measured response curves. Early steps decide composition; late steps decide line and "
        "texture. Releasing control near 70% lets the model redraw fine line work around the guide; ending at 35% keeps "
        "only the composition. The repo's ControlNetApply node is applied for the whole schedule; timing needs the advanced "
        "apply node or Krita's control-layer range."), refs=("D", "CN"), lab=True)
    for r, (lab, a, b, c) in enumerate([("Full control", 0, 1, TEAL), ("Release for line detail", 0, 0.7, AMBER),
                                        ("Composition only", 0, 0.35, ROSE), ("Delayed control", 0.2, 0.7, VIOLET)]):
        y = 2.45 + r * 0.82
        text(s, 0.6, y + 0.04, 2.8, 0.4, lab, size=14, color=TXT, bold=True)
        box(s, 3.6, y, 8.6, 0.42, fill=CARD, line=LINE, rounded=False)
        box(s, 3.6 + 8.6 * a, y, 8.6 * (b - a), 0.42, fill=c, line=None, rounded=False)
        text(s, 3.6 + 8.6 * a + 0.1, y + 0.07, 1.2, 0.3, f"{int(a * 100)}–{int(b * 100)}%", size=11, color="0B1220", bold=True)
    for k, lab in enumerate(["0%", "25%", "50%", "75%", "100%"]):
        x = 3.6 + 8.6 * k / 4
        box(s, x, 2.4, 0.01, 3.35, fill=LINE, line=None, rounded=False)
        text(s, x - 0.4, 5.8, 0.8, 0.3, lab, size=11, color=MUTED, align="c")
    text(s, 3.6, 6.15, 4.0, 0.3, "← composition, silhouette", size=12, color=TEAL)
    text(s, 8.2, 6.15, 4.0, 0.3, "line weight, texture →", size=12, color=AMBER, align="r")

    s = D.slide(CO, "Pose control must respect stylisation", "A skeleton carries joints, not anime proportions", notes=(
        "Allow-listed teaching image (AI-generated). Pose estimators are trained mostly on photographs and fail on "
        "foreshortening, occlusion and stylised proportions. Edit the skeleton by hand, keep pose weight moderate, and let a "
        "line-art guide carry the intended silhouette. The repo has no pose stage today; this is studio practice for Krita "
        "control layers."), refs=("D", "CN"))
    pic(s, "pose_action", 0.6, 2.3, 4.3, 4.3, label="Dynamic pose (teaching image)")
    acard(s, 5.2, 2.3, 3.65, 4.3, "Before sampling", "Overlay skeleton on canvas\nFix hidden or crossed limbs\nCheck left / right labels\nMatch canvas size and crop", bs=12.5)
    acard(s, 9.1, 2.3, 3.65, 4.3, "Stylised bodies", "Pose weight 0.5–0.7\nLine art for silhouette\nEnd pose control early\nRepaint hands after", accent=AMBER, bs=12.5)

    s = D.slide(CO, "Build a character consistency package", "A design sheet and review, not a repeated seed", notes=(
        "Allow-listed teaching image (AI-generated): silhouette and costume, palette and expression, contour design. The "
        "repo's character-1 concept references follow the same idea: one proposed adult duelist, two moods differing by pose "
        "and accent colour, shots across portrait, three-quarter and full body. Lock the sheet before generating variants."),
                refs=("IP", "AP"))
    pic(s, "character_pack", 0.6, 2.3, 7.4, 3.0)
    table(s, 8.3, 2.3, 4.45, [2.2, 2.25], [
        ["Lock", "Vary"],
        ["Checkpoint hash", "Pose"],
        ["Design tokens", "Shot / camera"],
        ["Reference crops", "Expression"],
        ["Palette words", "Setting"],
    ], rowh=0.6, size=13, first_col_bold=False)
    acard(s, 0.6, 5.55, 12.15, 1.0, "Sheet contents", "Front, profile, three-quarter • palette in words • costume landmarks • clearly adult proportions",
          bs=12.5)

    s = D.slide(CO, "Review identity across a set", "A review sheet turns ‘looks consistent’ into checks", notes=(
        "Allow-listed teaching image (AI-generated): one character in three scenes. Score each defining feature per image "
        "against the sheet; one failure on a defining feature fails the set. The table is a template, not a measured result."),
                refs=("IP",), lab=True)
    pic(s, "character_scenes", 0.6, 2.3, 12.15, 2.4)
    table(s, 0.6, 4.95, 12.15, [3.0, 3.05, 3.05, 3.05], [
        ["Defining feature", "Scene 1", "Scene 2", "Scene 3"],
        ["Hair shape + colour", "☐", "☐", "☐"],
        ["Costume landmarks, palette", "☐", "☐", "☐"],
        ["Face proportions, adult read", "☐", "☐", "☐"],
    ], rowh=0.4, size=12)

    s = D.slide(CO, "Sprites: one figure, never a sheet", "Workflow-level blocks fixed the 3×3 grid failure (RP-12F)", notes=(
        "Read from enemy_sprite.json: positive_block and negative_block are added to every sprite prompt. The word 'sprite' "
        "read as 'sprite sheet' and produced nine figures in the first style sample. Non-human enemies (E1) state "
        "'no humans, object' explicitly so a character card does not invent a person."), refs=("AP",), lab=True)
    wf = workflow("enemy_sprite")
    acard(s, 0.6, 2.3, 6.0, 1.6, "Positive block (every sprite)", wf["positive_block"], bs=13.5)
    acard(s, 6.75, 2.3, 6.0, 1.6, "Negative block (every sprite)", wf["negative_block"], accent=ROSE, bs=13)
    for j, (t, k) in enumerate([("“sprite”", "dim"), ("read as sprite sheet", "rose"), ("3×3 grid of figures", "rose"),
                                ("workflow blocks", "teal"), ("one figure → alpha", "solid")]):
        node(s, 0.6 + j * 2.47, 4.3, 2.2, 0.85, t, kind=k, size=13)
        if j < 4:
            arr(s, 2.8 + j * 2.47, 4.72, 3.07 + j * 2.47, 4.72, color=MUTED, w=1.5)
    text(s, 0.6, 5.5, 12.1, 0.8, "Words in a prompt are read in the model's vocabulary, not ours: test a new asset type on one prompt first.",
         size=13, color=AMBER)
