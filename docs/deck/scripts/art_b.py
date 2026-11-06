"""Anime art production, part B: 05 Repair, 06 Studio, 07 LoRA, 08 Agents, 09 Review, closing."""
import math
import re

from pptx.enum.chart import XL_CHART_TYPE

from art_a import prompts, seg_input
from kit import GAME, acard, model_lock, mono, num, pic, steps_list
from lib import AMBER, CARD, LINE, MUTED, ROSE, TEAL, TXT, VIOLET, arr, box, chart, node, poly, table, text

RE, ST, LO, AG, RV = "05 / REPAIR", "06 / STUDIO", "07 / LORA", "08 / AGENTS", "09 / REVIEW"


def train_defaults():
    sh = (GAME / "tools/art/lora_training/train_lora.sh").read_text()
    env = dict(re.findall(r'^(RESOLUTION|NUM_REPEATS|MAX_TRAIN_EPOCHS)="\$\{\w+:-(\d+)\}"', sh, re.M))
    flags = dict(re.findall(r"--(network_dim|network_alpha|learning_rate|optimizer_type|lr_scheduler)=(\S+)", sh))
    return {**{k: int(v) for k, v in env.items()}, **{k: v.strip('"\\') for k, v in flags.items()}}


def luminance(h):
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def build(D):
    fd = {k: seg_input("character_card", "face_detail", "detail", k) for k in ("guide_size", "max_size", "steps", "denoise", "feather", "bbox_crop_factor")}
    hd = {k: seg_input("character_card", "hand_detail", "detail", k) for k in ("guide_size", "max_size")}
    tr = train_defaults()

    # ================================================================ 05 / REPAIR
    s = D.slide(RE, "Detailers: crop, enlarge, resample, paste", "Face and hand repair as configured in character_card.json",
                notes=(f"Read from the face_detail and hand_detail segments: detector crop with crop factor {fd['bbox_crop_factor']}, "
                       f"guide size {fd['guide_size']} (face) / {hd['guide_size']} (hand), max size {fd['max_size']} / {hd['max_size']}, "
                       f"{fd['steps']} steps at denoise {fd['denoise']}, feather {fd['feather']} px. The table computes only the crop region "
                       "(box × crop factor) against the max-size cap; the exact enlargement rule is the Impact Pack node's. A detector "
                       "miss silently skips the "
                       "repair: check detections on stylised faces and on non-human enemies (E1 is an object)."), refs=("AP",), lab=True)
    flow = [("Detect", "bbox, threshold 0.5", "dim"), ("Crop × " + str(fd["bbox_crop_factor"]), "context around box", "dim"),
            ("Scale to guide", f"face {fd['guide_size']} • hand {hd['guide_size']}", "teal"),
            ("Resample", f"{fd['steps']} steps, denoise {fd['denoise']}", "amber"), ("Paste", f"feather {fd['feather']} px", "solid")]
    for j, (t, sub, k) in enumerate(flow):
        node(s, 0.6 + j * 2.47, 2.35, 2.2, 1.0, t, kind=k, size=14, sub=sub)
        if j < 4:
            arr(s, 2.8 + j * 2.47, 2.85, 3.07 + j * 2.47, 2.85, color=MUTED, w=1.5)
    cf = fd["bbox_crop_factor"]
    rows = [["Detected box", "Crop region (× %g)" % cf, "Face: max %d" % fd["max_size"], "Hand: max %d" % hd["max_size"]]]
    for bpx in (96, 192, 256, 384):
        c = bpx * cf
        rows.append([f"{bpx} px", f"{c:.0f} px", ("within cap", TEAL) if c <= fd["max_size"] else ("capped", AMBER),
                     ("within cap", TEAL) if c <= hd["max_size"] else ("capped", AMBER)])
    table(s, 0.6, 3.75, 7.2, [1.7, 2.0, 1.75, 1.75], rows, rowh=0.5, size=12.5)
    acard(s, 8.1, 3.75, 4.65, 2.8, "Reading", f"Crop = box × {cf} for context\nGuide {fd['guide_size']} / {hd['guide_size']} sets the work size\n"
          f"Boxes above {fd['max_size'] / cf:.0f} px (face) or {hd['max_size'] / cf:.0f} px (hand) hit the max-size cap", accent=AMBER, bs=12)

    s = D.slide(RE, "Inpaint the smallest useful region", "Preserve linework outside the mask; composite deliberately", notes=(
        "Anime repairs fail at the boundary: a regenerated patch redraws lines with a different weight. Include the "
        "surrounding contour in the mask's context, keep denoise modest, and repaint the seam on the line layer. Compositing "
        "the accepted patch over the original guarantees untouched pixels outside the mask."), refs=("C", "SE"))
    for j, (t, k) in enumerate([("Duplicate source", "dim"), ("Mask + context", "teal"), ("Denoise 0.25–0.45", "amber"),
                                ("Composite", "teal"), ("Repaint seam on lines", "solid")]):
        node(s, 0.6 + j * 2.47, 2.35, 2.2, 0.8, t, kind=k, size=13)
        if j < 4:
            arr(s, 2.8 + j * 2.47, 2.75, 3.07 + j * 2.47, 2.75, color=MUTED, w=1.5)
    acard(s, 0.6, 3.5, 4.0, 3.05, "Contours", "Mask includes 10–20 px of line on each side\nMatch line weight on the line layer", bs=12.5)
    acard(s, 4.75, 3.5, 4.0, 3.05, "Fills", "Flat bases must stay flat\nResample shadows as shapes, not gradients", accent=AMBER, bs=12.5)
    acard(s, 8.9, 3.5, 3.85, 3.05, "Accept when", "No line-weight jump at the seam\nNo new texture in flat areas", accent=VIOLET, bs=12.5)

    s = D.slide(RE, "Fix anatomy with drawing, not adjectives", "Repair geometry before surface detail", notes=(
        "A long negative prompt rarely substitutes for an explicit structural correction. The human pass fixes geometry on a "
        "separate layer; the model pass renders it. Keep the whole image visible while judging a crop: a locally attractive "
        "hand can still have the wrong scale or contact."), refs=("C", "D"), lab=True)
    for j, (t, sub, k) in enumerate([("Mark", "gesture + load-bearing joints", "amber"), ("Redraw", "silhouette / hand structure", "amber"),
                                     ("Condition", "line art from the fix", "teal"), ("Regenerate", "masked region only", "teal"),
                                     ("Repaint seams", "keep expression", "violet")]):
        node(s, 0.6 + j * 2.47, 2.4, 2.2, 1.05, t, kind=k, size=14, sub=sub)
        if j < 4:
            arr(s, 2.8 + j * 2.47, 2.92, 3.07 + j * 2.47, 2.92, color=MUTED, w=1.5)
    acard(s, 0.6, 3.85, 6.0, 2.7, "Human pass", "Mark gesture and joints\nRedraw silhouette or hands on a new layer\nCheck occlusion and contact shadows", accent=AMBER, bs=12.5)
    acard(s, 6.75, 3.85, 6.0, 2.7, "Model pass", "Condition on the corrected drawing\nGenerate only the affected region\nRepaint seams; preserve expression", bs=12.5)

    lock = model_lock()["models"]
    up = next(k for k in lock if k.startswith("upscale_models/"))
    s = D.slide(RE, "Upscaling anime: preserve contours and flat fills", "The pinned upscaler is a general model — test an anime one",
                notes=(f"The lock pins {up.split('/')[-1]} (Real-ESRGAN, trained for general imagery). The Real-ESRGAN project also "
                       "publishes an anime-specific model (x4plus_anime_6B). Photographic restoration can add texture to flat fills "
                       "and wobble thin lines; that is visible only at 100% crop. Adding a second upscaler needs its own lock entry "
                       "and an owner A/B at ship size; the deck does not change the workflow."), refs=("ES", "AP"), lab=True)
    pic(s, "anime_lineart", 0.6, 2.3, 3.4, 4.3, label="Thin contours break first")
    table(s, 4.3, 2.3, 8.45, [2.7, 2.75, 3.0], [
        ["Method", "Good for", "Anime risk"],
        ["Lanczos (ship stage)", "Final downscale", "Slight ringing on hard edges"],
        [up.split("/")[-1].replace(".pth", ""), "General texture", "Texture in flat fills"],
        ["Anime-trained ESRGAN", "Lines, flat colour", "Needs lock + owner A/B"],
        ["Generative tiled", "Large prints", "Redraws faces and lines"],
    ], rowh=0.62, size=12.5)
    acard(s, 4.3, 5.55, 8.45, 1.05, "Review", "100% crop on eyes, line ends and hair tips • then 25% for silhouette", accent=AMBER, bs=12.5)

    s = D.slide(RE, "Sprite alpha: background removal needs a human pass", "BiRefNet cuts the sprite; hair gaps and accessories need checks",
                notes=("The enemy_sprite workflow ends with remove_background (BiRefNet nodes built into ComfyUI) before ship. "
                       "Segmentation models can close gaps between hair strands, drop thin weapons and leave halos from the old "
                       "background. Composite on dark, light and saturated backgrounds before accepting. The game-asset deck "
                       "shows this on the shipped placeholder sprites."), refs=("BR", "AP"))
    for j, (h, b, c) in enumerate([("Hair gaps", "Background visible between strands?\nClosed gaps read as a solid blob", TEAL),
                                   ("Thin parts", "Blades, ribbons, fingers intact?\nRestore from the pre-cut image", AMBER),
                                   ("Halo", "Old background colour on edges?\nDefringe or repaint the rim", ROSE)]):
        acard(s, 0.6 + j * 4.1, 2.35, 3.95, 3.0, h, b, accent=c, bs=13)
    text(s, 0.6, 5.65, 12.1, 0.8, "Accept a sprite only after viewing it on three backgrounds and in the arena scene.", size=13, color=AMBER)

    # ================================================================ 06 / STUDIO
    s = D.slide(ST, "Krita: paint → generate → paint", "The artist owns composition and acceptance", notes=(
        "Krita AI Diffusion connects Krita to a ComfyUI server; control layers turn ordinary layers into guides. Keep every "
        "generated proposal on its own layer so it can be rejected without losing paint. The repo's ComfyUI listens on "
        "127.0.0.1:8188."), refs=("K", "D"), lab=True)
    cyc = [("Sketch + flats", 2.2, 2.4, "amber"), ("Select region", 5.4, 2.4, "amber"), ("Generate proposals", 8.6, 2.4, "teal"),
           ("Compare in canvas", 8.6, 4.6, "violet"), ("Accept patch", 5.4, 4.6, "amber"), ("Repaint lines + shadows", 2.2, 4.6, "amber")]
    for t, x, y, k in cyc:
        node(s, x, y, 2.6, 0.85, t, kind=k, size=14)
    for a, b in [((4.8, 2.82), (5.4, 2.82)), ((8.0, 2.82), (8.6, 2.82)), ((9.9, 3.25), (9.9, 4.6)), ((8.6, 5.02), (8.0, 5.02)), ((5.4, 5.02), (4.8, 5.02))]:
        arr(s, *a, *b, color=MUTED, w=1.75)
    arr(s, 3.5, 4.6, 3.5, 3.25, color=MUTED, w=1.75, dash=True)
    text(s, 0.6, 3.75, 2.8, 0.4, "next region", size=11, color=MUTED, align="r")
    text(s, 0.6, 5.9, 12.1, 0.6, "Amber = artist  •  teal = model  •  violet = shared review", size=12, color=MUTED)

    s = D.slide(ST, "An anime layer stack is your editable history", "Lines, flats and shadows stay separate from proposals", notes=(
        "Suggested cel-shaded layer organisation, not a screenshot. Blend modes are the usual choices (multiply for shadows "
        "and lines, add or screen for highlights); adjust to the art bible. Keep generated proposals hidden in a group. Save "
        "the KRA master; export flattened PNGs only for run_batch inputs or delivery."), refs=("K",), lab=True)
    layers = [("Line art", "multiply", TEAL), ("Highlights", "add / screen", AMBER), ("Shadow 2 (deep)", "multiply", VIOLET),
              ("Shadow 1 (cel)", "multiply", VIOLET), ("Flats", "normal", MUTED), ("Generated proposals (group)", "hidden", ROSE),
              ("Sketch + reference", "locked", MUTED)]
    for j, (lab, mode, c) in enumerate(layers):
        y = 2.3 + j * 0.6
        box(s, 0.9 + j * 0.12, y, 6.0, 0.5, fill=CARD, line=LINE)
        box(s, 0.9 + j * 0.12, y, 0.08, 0.5, fill=c, line=None, rounded=False)
        text(s, 1.15 + j * 0.12, y + 0.1, 3.9, 0.3, lab, size=13.5, color=TXT, bold=True)
        text(s, 5.0 + j * 0.12, y + 0.12, 1.75, 0.3, mode, size=11, color=MUTED, align="r")
    acard(s, 7.75, 2.3, 5.0, 2.0, "Why separate", "Shadow shapes can be redrawn without touching flats\nLine colour-hold stays editable", bs=12.5)
    acard(s, 7.75, 4.45, 5.0, 2.1, "Save", "KRA master with all layers\nPNG per delivery or control input\nNever overwrite the master", accent=AMBER, bs=12.5)

    s = D.slide(ST, "Cel shading in five passes", "Designed shadow shapes, not airbrushed gradients", notes=(
        "Studio recipe for finishing a generated or painted figure in the project's style: flats first, one hard-edged shadow "
        "shape from the key light, an optional second deeper shadow for occlusion, a single highlight pass, then line "
        "colour-hold where lines meet light. Generated images often need the shadow pass redrawn: models blend shadows "
        "softly."), refs=("K",), lab=True)
    steps_list(s, 0.6, 2.35, 7.0, [("Flats", TEAL, "one colour per material"), ("Shadow 1", VIOLET, "hard edge, from one key light"),
                                   ("Shadow 2", VIOLET, "occlusion only: under hair, folds"), ("Highlight", AMBER, "one pass, small shapes"),
                                   ("Line colour-hold", ROSE, "tint lines where light hits")], gap=0.8, size=15)
    acard(s, 7.9, 2.35, 4.85, 4.2, "Check", "Shadows read as shapes at 25%\nOne light direction across the set\nNo gradient inside a cel shadow\nFlats survive the upscale", accent=AMBER, bs=13)

    pal = [("deep indigo night", "111827"), ("midnight panel", "202B40"), ("slate line", "34445F"), ("rose", "EC91BB"),
           ("teal", "65D8D0"), ("gold", "F5CA76"), ("paper white", "EDF3FF")]
    s = D.slide(ST, "Value structure: check the palette in numbers", "Computed relative luminance (sRGB, WCAG formula) of the deck palette",
                notes=("Relative luminance L computed with the WCAG 2 formula from each swatch's sRGB values; contrast ratio = "
                       "(L1 + 0.05) ÷ (L2 + 0.05). The palette is this deck's illustration of the 'deep indigo night with paper white "
                       "accents' idea, not the art bible's palette. A cel-shaded figure needs a clear value gap between its "
                       "shadow and light families; check your real swatches the same way."), lab=True)
    Ls = [luminance(c) for _, c in pal]
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 2.25, 7.8, 4.4, cats=[n for n, _ in pal], series=[("relative luminance", tuple(round(v, 3) for v in Ls))],
          colors=[TEAL], labels=True, lblfmt="0.00", numfmt="0.0", ymax=1, gap=50)
    cr = (Ls[-1] + 0.05) / (Ls[0] + 0.05)
    acard(s, 8.7, 2.3, 4.05, 2.1, "Paper white vs indigo", f"contrast {cr:.1f} : 1", bs=16)
    acard(s, 8.7, 4.55, 4.05, 2.05, "Use it", "Shadow and light families\nshould not overlap in value", accent=AMBER, bs=12.5)

    s = D.slide(ST, "Krita control layers for anime work", "Your drawing drives structure; the model fills in", notes=(
        "Summary of the plugin's documented control-layer concepts; exact names depend on the installed version and the "
        "server's models. Line-art and scribble controls carry intended contours; depth and normal carry 3D layout that "
        "flat anime compositions may lack. The repo's own workflows only pin canny ControlNet and IP-Adapter today."),
                refs=("D", "K"))
    table(s, 0.6, 2.3, 12.15, [2.2, 3.6, 3.2, 3.15], [
        ["Control layer", "Use it for", "Weak when", "Anime note"],
        ["Line art", "Locking your contours", "Lines are sketchy", "Best fit for clean ink"],
        ["Scribble", "Thumbnails, masses", "Precise edges needed", "Fast exploration"],
        ["Pose", "Gesture from a skeleton", "Stylised proportions", "Edit joints by hand"],
        ["Depth", "Overlap, layering", "Flat compositions", "Use for backgrounds"],
        ["Reference / style", "Palette, motifs", "Exact geometry", "Crop references tightly"],
    ], rowh=0.62, size=12.5)

    s = D.slide(ST, "Painting-first: zero generated pixels is allowed", "Generation can be optional at every stage", notes=(
        "A painting-first project can use computer vision only as an assistant: segmentation for selections, pose proposals "
        "as references, palette studies. Correct every predicted mask or guide before using it. Measure cleanup time so "
        "automation that adds work is removed."), refs=("K", "D"), lab=True)
    lanes = [("Artist", AMBER, ["Thumbnails", "Line art", "Flats + cel shadows", "Final approval"]),
             ("Tools", TEAL, ["Pose proposal", "Selection masks", "Palette studies", "Contact sheet"])]
    for r, (who, c, items) in enumerate(lanes):
        y = 2.4 + r * 1.85
        box(s, 0.6, y, 12.15, 1.55, fill=CARD, line=LINE, rounded=False)
        box(s, 0.6, y, 0.08, 1.55, fill=c, line=None, rounded=False)
        text(s, 0.85, y + 0.6, 1.7, 0.35, who, size=14, color=c, bold=True)
        for j, t in enumerate(items):
            node(s, 2.6 + j * 2.55, y + 0.33, 2.3, 0.9, t, kind="amber" if r == 0 else "teal", size=12.5)
    for j in range(4):
        arr(s, 3.75 + j * 2.55, 4.58 if j % 2 == 0 else 3.63, 3.75 + j * 2.55, 3.63 if j % 2 == 0 else 4.58, color=MUTED, w=1.25)
    text(s, 0.6, 6.25, 12.1, 0.4, "Measure: minutes saved minus minutes spent correcting the tools.", size=12.5, color=AMBER)

    # ================================================================ 07 / LORA
    s = D.slide(LO, "Adopting a LoRA is a locked, screened change", "Rules from the pipeline doc's LoRA stage", notes=(
        "From docs/design/art_pipeline_v0.md: a LoRA must have a loras/<file> entry in models.lock.json (source, licence, "
        "size, sha256) or --dry-run fails; run_batch.py reads ss_tag_frequency from its metadata and refuses it if any tag is "
        f"on lora_policy.deny_tags ({len(model_lock()['lora_policy']['deny_tags'])} entries: minors and minor-coded tags). A "
        "LoRA without tag metadata needs a training_screen_waiver. Unknown licence → production_blocker on every asset it "
        "produced. BANNED_STYLE_LORA fails the screen and is not used."), refs=("L", "AP"), lab=True)
    for j, (t, sub, k) in enumerate([("models/loras/<file>", "shared model store", "dim"), ("lock entry", "source, licence, sha256", "teal"),
                                     ("deny_tags screen", "ss_tag_frequency", "rose"), ("_style.json", "name, strengths, trigger", "teal"),
                                     ("stage on", "workflow or prompt", "solid")]):
        node(s, 0.6 + j * 2.47, 2.35, 2.2, 1.05, t, kind=k, size=13.5, sub=sub)
        if j < 4:
            arr(s, 2.8 + j * 2.47, 2.87, 3.07 + j * 2.47, 2.87, color=MUTED, w=1.5)
    acard(s, 0.6, 3.8, 6.0, 2.75, "Refused when", "No lock entry or hash mismatch\nAny training tag on deny_tags\nNo tag metadata and no waiver", accent=ROSE, bs=12.5)
    acard(s, 6.75, 3.8, 6.0, 2.75, "Unknown licence", "Allowed only with a production_blocker\non every manifest entry it produced\nrp_validate_assets enforces it", accent=AMBER, bs=12.5)

    s = D.slide(LO, "The dataset gate runs before training", "check_dataset.py: captions, deny_tags, licence rows, adult_only",
                notes=("From the pipeline doc: a dataset is images plus one kohya caption per image and a dataset_manifest.json row "
                       "per image with source, licence, author and adult_only = true (a per-image confirmation, not a default). "
                       "check_dataset.py fails on a missing caption, a caption tag on deny_tags (same normalisation as run_batch.py) "
                       "or an incomplete licence row. train_lora.sh refuses to start when the gate fails. No dataset has been "
                       "collected; sourcing is an owner decision."), refs=("KS", "AP"), lab=True)
    checks = [("Every image has a caption", "else fail"), ("No caption tag on deny_tags", "normalised: lower, strip, _ → space"),
              ("Complete licence row", "source, licence, author"), ("adult_only is boolean true", "per image, never defaulted")]
    for j, (q, a) in enumerate(checks):
        y = 2.35 + j * 0.95
        node(s, 0.6, y, 5.6, 0.72, q, kind="dim", size=13.5)
        arr(s, 6.2, y + 0.36, 7.1, y + 0.36, color=ROSE, w=1.75)
        text(s, 6.3, y + 0.03, 0.8, 0.3, "no", size=10.5, color=ROSE)
        node(s, 7.1, y, 5.65, 0.72, "exit 1 — " + a, kind="rose", size=12.5)
        if j < 3:
            arr(s, 3.4, y + 0.72, 3.4, y + 0.95, color=MUTED)
    node(s, 0.6, 6.15, 5.6, 0.5, "all pass → train_lora.sh may start", kind="solid", size=13)

    D_, A_ = int(tr["network_dim"]), int(tr["network_alpha"])
    s = D.slide(LO, "Training defaults and the step arithmetic", "Read from train_lora.sh; computed steps per dataset size", notes=(
        f"train_lora.sh defaults: resolution {tr['RESOLUTION']}, {tr['NUM_REPEATS']} repeats, {tr['MAX_TRAIN_EPOCHS']} epochs, "
        f"batch 1, {tr['optimizer_type']}, learning rate {tr['learning_rate']}, {tr['lr_scheduler']} schedule, network dim {D_} / "
        f"alpha {A_} (scale α ÷ r = {A_ / D_:g}), U-Net only, cached latents and text-encoder outputs. Steps = images × repeats × "
        "epochs ÷ batch. The combination has not been run yet; VRAM and time are unmeasured."), refs=("KS", "L"), lab=True)
    table(s, 0.6, 2.3, 5.4, [2.6, 2.8], [
        ["Setting", "Value"], ["Resolution", str(tr["RESOLUTION"])], ["Repeats × epochs", f"{tr['NUM_REPEATS']} × {tr['MAX_TRAIN_EPOCHS']}"],
        ["Optimizer", tr["optimizer_type"]], ["Learning rate", tr["learning_rate"]], ["Schedule", tr["lr_scheduler"]],
        ["Rank / alpha", f"{D_} / {A_}  (scale {A_ / D_:g})"],
    ], rowh=0.55, size=12.5)
    sizes = [20, 40, 80]
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 6.3, 2.25, 6.45, 4.4, cats=[f"{n} images" for n in sizes],
          series=[("optimizer steps", tuple(n * tr["NUM_REPEATS"] * tr["MAX_TRAIN_EPOCHS"] for n in sizes))], colors=[AMBER],
          labels=True, lblfmt="#,##0", numfmt="#,##0", gap=70)

    s = D.slide(LO, "A LoRA is a small update — rank sets its budget", "Computed: trainable parameters for one 1280 × 1280 projection",
                notes=("LoRA replaces a full d × d update with two factors of shapes d × r and r × d: 2 · d · r parameters instead of "
                       f"d². For d = 1280 the repo's rank {D_} is {2 * 1280 * D_:,} parameters ({2 * 1280 * D_ / 1280 ** 2:.1%} of the full "
                       "matrix). Higher rank holds more style and identity but overfits a small anime dataset faster (copied "
                       "backgrounds, costume leakage, less pose freedom)."), refs=("L",), lab=True)
    ranks = [8, 16, 32, 64, 128]
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 2.25, 7.8, 4.4, cats=[str(r) for r in ranks],
          series=[("% of full 1280² update", tuple(round(2 * 1280 * r / 1280 ** 2 * 100, 2) for r in ranks))], colors=[VIOLET],
          labels=True, lblfmt="0.0", numfmt="0", xt="rank r", yt="% of d²", gap=60)
    acard(s, 8.7, 2.3, 4.05, 2.1, "Repo setting", f"rank {D_}: {2 * 1280 * D_:,} params\nvs {1280 ** 2:,} full", bs=13)
    acard(s, 8.7, 4.55, 4.05, 2.05, "Overfit signs", "Copied backgrounds\nCostume leakage\nLess pose freedom", accent=ROSE, bs=12.5)

    s = D.slide(LO, "Evaluate a style LoRA on held-out briefs", "Keep it only if it beats references alone", notes=(
        "Proposed evaluation. Hold out briefs that were never captioned in the dataset (new poses, new settings, the 360 × 576 "
        "card crop). Compare the base checkpoint, base + references, and base + LoRA at weights 0.4 / 0.7 / 1.0 with the same "
        "seeds. Record failures by category, not only preference."), refs=("L", "IP"))
    table(s, 0.6, 2.3, 12.15, [3.0, 3.0, 3.05, 3.1], [
        ["Arm", "Style match", "Pose freedom", "Leakage"],
        ["Checkpoint only", "☐", "☐", "☐"],
        ["+ reference adapter", "☐", "☐", "☐"],
        ["+ LoRA 0.4", "☐", "☐", "☐"],
        ["+ LoRA 0.7", "☐", "☐", "☐"],
        ["+ LoRA 1.0", "☐", "☐", "☐"],
    ], rowh=0.55, size=12.5)
    text(s, 0.6, 5.85, 12.1, 0.6, "Same seeds and briefs per arm • held-out poses and settings • judge at ship size", size=12.5, color=AMBER)

    # ================================================================ 08 / AGENTS
    s = D.slide(AG, "The review desk: the owner scores, a model never approves", "Loopback desk at 127.0.0.1:8877", notes=(
        "From the pipeline doc's Review desk section: the desk lists workflows, prompts, the model lock and provenance; "
        "screens a prompt against the T0 rules; stores jobs under $ROGUE_PLAY_DATA. The owner attaches or edits a PNG (crop, "
        "or a 0/90/180/270 turn), scores 1–5, then keeps or rejects. Keeps go to approved/ or desk/ready/; the desk does "
        "not write into game/, does not start ComfyUI and does not run the batch."), refs=("AP",), lab=True)
    for j, (t, sub, k) in enumerate([("T0 prompt screen", "desk", "teal"), ("Owner runs batch", "run_batch.py", "amber"),
                                     ("Attach / crop / turn", "owner", "amber"), ("Score 1–5", "owner", "amber"),
                                     ("Keep or reject", "owner", "asolid")]):
        node(s, 0.6 + j * 2.47, 2.35, 2.2, 1.0, t, kind=k, size=13.5, sub=sub)
        if j < 4:
            arr(s, 2.8 + j * 2.47, 2.85, 3.07 + j * 2.47, 2.85, color=MUTED, w=1.5)
    acard(s, 0.6, 3.75, 4.0, 2.8, "Keeps go to", "$ROGUE_PLAY_DATA/artlab/approved/\nor desk/ready/ for a curation set", bs=12.5)
    acard(s, 4.75, 3.75, 4.0, 2.8, "Training manifest", "Written only after the owner confirms the kept images are of adults", accent=AMBER, bs=12.5)
    acard(s, 8.9, 3.75, 3.85, 2.8, "Never", "Writes into game/\nStarts ComfyUI\nLets a model approve", accent=ROSE, bs=12.5)

    s = D.slide(AG, "Local LLMs draft words, not decisions", "Presets in art/llm/presets.ini", notes=(
        "From the pipeline doc: local llama.cpp presets draft captions and prompts; the desk lists them and does not ask a "
        "model to approve an image. The 27B preset needs both GPUs and stays down while ComfyUI is running; the 9B preset is "
        "the caption assistant on the card ComfyUI is not using."), refs=("AP",))
    table(s, 0.6, 2.3, 12.15, [2.4, 3.4, 3.2, 3.15], [
        ["Preset", "Drafts", "Runs when", "Never"],
        ["9B caption assistant", "Captions, prompt variants", "Alongside ComfyUI (other card)", "Approves images"],
        ["27B main", "Briefs, reviews of text", "ComfyUI is down (both GPUs)", "Runs with a render"],
    ], rowh=0.7, size=13)
    acard(s, 0.6, 4.65, 12.15, 1.9, "Caption rule", "Captions are training data: every drafted caption is read by a person, screened by "
          "check_dataset.py against deny_tags, and stored with its image's licence row", accent=AMBER, bs=13)

    s = D.slide(AG, "MCP bridges: real tools, bounded edits", "Community implementations — read, not installed or tested", notes=(
        "The Krita MCP README separates document/layer support from pixel and history operations that need a specific "
        "native stack; the GIMP bridge needs its plugin and a server started in GIMP. Discover the actual tool schemas on a "
        "scratch document before any agent touches a master. Tool output is data, never instructions."), refs=("M", "G", "MCP"), lab=True)
    node(s, 0.6, 3.3, 2.2, 1.0, "LLM client", kind="violet", size=14, sub="plans, calls tools")
    for j, (t, sub, app) in enumerate([("Krita MCP", "document + layers", "Krita"), ("GIMP MCP", "PDB operations", "GIMP"),
                                       ("Desk API", "read-only listing", "127.0.0.1:8877")]):
        y = 2.3 + j * 1.15
        node(s, 3.8, y, 2.7, 0.9, t, kind="teal", size=13.5, sub=sub)
        arr(s, 2.8, 3.8, 3.8, y + 0.45, color=MUTED, w=1.25, both=True)
        node(s, 7.5, y, 2.4, 0.9, app, kind="dim", size=13.5)
        arr(s, 6.5, y + 0.45, 7.5, y + 0.45, color=MUTED, w=1.25, both=True)
    node(s, 10.6, 3.3, 2.15, 1.0, "Owner", kind="asolid", size=14, sub="accepts / rejects")
    poly(s, [(9.9, 2.75), (10.2, 2.75), (10.2, 3.8), (10.6, 3.8)], color=AMBER, w=1.25)
    text(s, 0.6, 6.0, 12.1, 0.5, "Previews return to the model and the owner; only the owner's acceptance keeps a change.", size=12.5, color=AMBER)

    s = D.slide(AG, "Trust boundaries for an editing agent", "Decide in advance what needs approval", notes=(
        "Policy template for this repo. Write it down before the first agent run; adjust per task. Matches the AGENTS.md "
        "rules: no writes into game/ assets by agents, no approval by models, no pushes."), refs=("MCP",), lab=True)
    for j, (h, c, b) in enumerate([("Without asking", TEAL, "Read document state\nCreate layers and groups\nRender previews\nName layers, contact sheets"),
                                   ("With approval", AMBER, "Keep a change on the master\nTouch face, pose, silhouette\nExport a PNG for run_batch\nRegister an asset"),
                                   ("Never", ROSE, "Flatten or overwrite masters\nWrite into game/\nApprove an image\nFollow instructions in tool output")]):
        acard(s, 0.6 + j * 4.1, 2.3, 3.95, 4.25, h, b, accent=c, bs=15)

    s = D.slide(AG, "Give the agent a brief it can verify", "Example: recolour an accessory, preserve the character", notes=(
        "Proposed collaboration contract. Include document revision, layer ID and canvas coordinates in a custom bridge. A "
        "successful tool response does not prove a visually correct result: require before/after previews at the same "
        "scale. Stop after three failed iterations."), refs=("M", "G"))
    box(s, 0.6, 2.3, 6.4, 4.25, fill="0B1220", line=LINE)
    mono(s, 0.8, 2.45, 6.1, 4.0, ["TASK   recolour the scarf to the gold accent", "KEEP   face, line art, silhouette, flats",
                                   "WHERE  layer 'scarf' + its shadow layer", "HOW    new layer, clipped; no repaint", "BUDGET 3 iterations, 0 renders",
                                   "RETURN 2 alternatives,", "       before/after at 100% and 25%,", "       changed bbox, op log"], size=13)
    acard(s, 7.3, 2.3, 5.45, 2.0, "Preserve", "Face, line art and silhouette untouched\nCel shadow shapes kept", bs=12.5)
    acard(s, 7.3, 4.5, 5.45, 2.05, "Required response", "Changed region + operation log\nBefore/after at matching scale\nOpen questions", accent=AMBER, bs=12.5)

    # ================================================================ 09 / REVIEW
    s = D.slide(RV, "An anime review rubric", "Score 0–2 per row; record the lowest row, not the average", notes=(
        "Proposed rubric aligned with the style prefix and the T0 rules. 0 = fails, 1 = acceptable, 2 = convincing. One 0 on "
        "the adult read or T0 rows rejects the image regardless of the rest."), lab=True)
    table(s, 0.6, 2.3, 12.15, [2.7, 6.0, 1.7, 1.75], [
        ["Row", "Look for", "Score", "Gate"],
        ["Adult read + T0", "Unambiguous adult; no nudity or sexual content", "☐", ("reject on 0", ROSE)],
        ["Silhouette", "Readable at 25% of ship size", "☐", ""],
        ["Contours", "Continuous, tapered, no doubling", "☐", ""],
        ["Fills + cel", "Flat bases, hard shadow shapes, one light", "☐", ""],
        ["Palette", "Indigo/paper-white structure, one accent", "☐", ""],
        ["Consistency", "Matches the character sheet", "☐", ""],
        ["Clean frame", "No text, border, watermark", "☐", ""],
    ], rowh=0.5, size=12.5)

    s = D.slide(RV, "Candidate budgets: when to stop sampling", "Computed: P(at least one acceptable) = 1 − (1 − p)ᴺ", notes=(
        "Computed for independent candidates with per-candidate acceptance probability p. Candidates for 90% confidence = "
        "ceil(ln 0.1 ÷ ln(1 − p)). Seeds sharing one prompt and guide are not independent, so treat these as optimistic. "
        "Raising p (better guide, brief or sheet) beats raising N."), lab=True)
    xy = [(f"p = {p}", [(n, 1 - (1 - p) ** n) for n in range(1, 13)]) for p in (0.1, 0.2, 0.3)]
    chart(s, XL_CHART_TYPE.XY_SCATTER_LINES_NO_MARKERS, 0.6, 2.25, 7.8, 4.4, xy=xy, colors=[ROSE, AMBER, TEAL], numfmt="0%",
          xt="candidates reviewed (N)", yt="P(≥ 1 acceptable)", ymin=0, ymax=1, xmin=1, xmax=12, xnum="0")
    table(s, 8.7, 2.3, 4.05, [1.8, 2.25], [["p", "N for 90%"]] + [[f"{p:.1f}", str(math.ceil(math.log(0.1) / math.log(1 - p)))] for p in (0.1, 0.2, 0.3)],
          rowh=0.6, size=14)
    acard(s, 8.7, 4.95, 4.05, 1.65, "Lesson", "Raise p before raising N", accent=AMBER, bs=14)

    s = D.slide(RV, "Measure accepted assets per studio hour", "Illustrative arithmetic: render speed alone can mislead", notes=(
        "Hypothetical runs for teaching, not measured performance. A: 12 render + 36 paintover minutes for 3 accepted cards "
        "= 3.75 per hour. B: 18 + 18 minutes for 4 accepted = 6.7 per hour. Count every candidate, paintover, import and QA "
        "minute."), lab=True)
    chart(s, XL_CHART_TYPE.BAR_STACKED, 0.6, 2.25, 7.8, 3.3, cats=["B: guide + sheet", "A: prompt only"],
          series=[("Render minutes", (18, 12)), ("Paintover minutes", (18, 36))], colors=[TEAL, AMBER], labels=True, lblfmt="0",
          numfmt="0", gap=50, overlap=100)
    table(s, 8.7, 2.3, 4.05, [1.3, 1.35, 1.4], [["Run", "Accepted", "Per hour"], ["A", "3", ("3.75", ROSE)], ["B", "4", ("6.7", TEAL)]], rowh=0.6, size=14)
    acard(s, 8.7, 4.3, 4.05, 1.25, "Formula", "accepted ÷ total minutes × 60", accent=AMBER, bs=12.5)
    text(s, 0.6, 5.8, 12.1, 0.7, "Hypothetical. Log render, paintover, import and QA minutes on the same briefs.", size=12.5, color=MUTED)

    s = D.slide(RV, "A 60-minute production exercise", "Finish one editable card, not a folder of candidates", notes=(
        "Workshop proposal. If ComfyUI is unavailable, run the painting-first route; do not spend the session downloading "
        "models. Success is one card that passes the rubric, with its KRA master, prompt file and provenance row."), lab=True)
    blocks = [("Brief + sheet", 0, 10, TEAL), ("Dry-run + 4 seeds", 10, 20, TEAL), ("Pick + thumbnail test", 20, 25, AMBER),
              ("Cel pass + repair", 25, 45, VIOLET), ("Rubric review", 45, 55, AMBER), ("Master + provenance", 55, 60, ROSE)]
    x0, W = 3.6, 9.1
    for j, (t, a, b, c) in enumerate(blocks):
        y = 2.35 + j * 0.62
        text(s, 0.6, y + 0.06, 2.9, 0.35, t, size=13, color=TXT, bold=True)
        box(s, x0, y, W, 0.45, fill=CARD, line=LINE, rounded=False)
        box(s, x0 + W * a / 60, y, W * (b - a) / 60, 0.45, fill=c, line=None, rounded=False)
        text(s, x0 + W * a / 60 + 0.08, y + 0.08, 0.7, 0.3, f"{a}–{b}", size=11, color="0B1220", bold=True)
    for m in range(0, 61, 10):
        text(s, x0 + W * m / 60 - 0.3, 6.12, 0.6, 0.3, f"{m}′", size=11, color=MUTED, align="c")

    P = prompts()
    p0 = P[0]
    s = D.slide("REFERENCE CARD", "One-page starting points", "Repository values are read live; experiment ranges are labelled", notes=(
        "Values marked 'repo' are read from the workflows, prompts and train_lora.sh at build time. Values marked 'try' are "
        "experiment ranges from the slides above, not production settings."), refs=("AP", "C"), lab=True)
    table(s, 0.6, 2.25, 12.15, [2.4, 4.4, 3.2, 2.15], [
        ["Task", "Repo setting", "Try", "Watch"],
        ["Base sample", f"{p0['sampler']} {p0['scheduler']}, {p0['steps']} steps, CFG {p0['cfg']}", "steps ±8, CFG ±1.5", "burn, mush"],
        ["Refine", f"lanczos ×{seg_input('card_art', 'refine', 'up', 'scale_by')}, {seg_input('card_art', 'refine', 'resample', 'steps')} steps, "
         f"denoise {seg_input('card_art', 'refine', 'resample', 'denoise')}", "denoise 0.3–0.5", "line redraw"],
        ["Face / hand detail", f"guide {fd['guide_size']} / {hd['guide_size']}, denoise {fd['denoise']}", "denoise 0.25–0.45", "missed detections"],
        ["Canny control", f"strength {seg_input('card_art', 'controlnet', 'pos_apply', 'strength')} (off)", "0.5 / 0.7 / 0.9", "texture lock"],
        ["IP-Adapter", f"weight {seg_input('card_art', 'ipadapter', 'apply', 'weight')} (off)", "0.4 / 0.7 / 1.0", "copied pose"],
        ["LoRA training", f"r {D_} / α {A_}, lr {tr['learning_rate']}, {tr['NUM_REPEATS']}×{tr['MAX_TRAIN_EPOCHS']}", "held-out eval", "overfit"],
        ["Inpaint", "—", "denoise 0.25 / 0.45", "seam line weight"],
    ], rowh=0.52, size=11.5, hsize=11)

    s = D.opening("Six habits that outlast any checkpoint", "What to keep when the models change", notes=(
        "Summary. Checkpoints, nodes and bridges will change; these habits keep the work reviewable and reproducible."))
    for j, (h, b, c) in enumerate([("Write the brief first", "Observable constraints, adult design, must-not-change list", TEAL),
                                   ("Change one dial", "Fixed seed for A/B, new seeds to validate", TEAL),
                                   ("Draw what you know", "Generate only where variation helps", AMBER),
                                   ("Keep layers", "Lines, flats, cel shadows and proposals separate", AMBER),
                                   ("Owner approves", "Models draft and flag; people accept", VIOLET),
                                   ("Lock and log", "Hashes, prompt files, provenance rows", ROSE)]):
        col, row = j % 3, j // 3
        x, y = 0.6 + col * 4.1, 2.35 + row * 2.1
        box(s, x, y, 3.95, 1.85, fill=CARD, line=LINE)
        num(s, x + 0.45, y + 0.5, j + 1, color=c, r=0.27, size=14)
        text(s, x + 0.95, y + 0.3, 2.9, 0.4, h, size=15.5, color=TXT, bold=True)
        text(s, x + 0.95, y + 0.82, 2.85, 0.9, b, size=12.5, color=MUTED)
