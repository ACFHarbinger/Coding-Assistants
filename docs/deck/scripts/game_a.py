"""Anime game-asset delivery, part A: opening, 01 Contract, 02 Cards, 03 Sprites."""
import glob
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps
from pptx.enum.chart import XL_CHART_TYPE

from art_a import prompts
from kit import GAME, acard, asset_manifest, derived_pic, game_image, game_pic, mono, pic, workflow
from lib import AMBER, LINE, MUTED, ROSE, TEAL, TXT, VIOLET, arr, box, chart, node, table, text

CT, CA, SP = "01 / CONTRACT", "02 / CARDS", "03 / SPRITES"

SECTIONS = [
    (CT, "Manifest, inventory and provenance"),
    (CA, "Frame, grammar and readability"),
    (SP, "Baselines, alpha and animation"),
    ("04 / TEXTURES", "Memory, atlases and filtering"),
    ("05 / SCENES", "Backgrounds, parallax and VFX"),
    ("06 / INTEGRATION", "Import, tiers and the build gate"),
    ("07 / QA", "Human + agent checks and handoff"),
]

SPRITES = ["e1_sparring_partner", "e2_street_duelist", "e3_twin_blades", "elite_rival_adept"]


def project_setting(key):
    for line in (GAME / "project.godot").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


def card_frame_min():
    m = re.search(r"custom_minimum_size = Vector2\((\d+), (\d+)\)", (GAME / "scenes/ui/card_frame.tscn").read_text())
    return int(m.group(1)), int(m.group(2))


def png_files(kind_dir):
    return sorted(glob.glob(str(GAME / "assets" / kind_dir / "*.png")))


def feet(rel, thr=128):
    a = game_image(rel).getchannel("A").point(lambda v: 255 if v > thr else 0)
    return a.getbbox()


def on_bg(rel, color):
    sp = game_image(rel).convert("RGBA")
    bg = Image.new("RGBA", sp.size, color)
    bg.alpha_composite(sp)
    return bg.convert("RGB")


def build(D):
    man = asset_manifest()
    cards = [Path(f).name for f in png_files("cards")]
    vw, vh = int(project_setting("window/size/viewport_width")), int(project_setting("window/size/viewport_height"))
    tf = project_setting("textures/canvas_textures/default_texture_filter")
    fw, fh = card_frame_min()

    # ================================================================ opening
    s = D.opening("Anime game-asset delivery", "Rogue Play • cards, sprites, backgrounds and VFX from candidate to build", notes=(
        "Anime-only course. The game images on these slides are the repository's own shipped T0 placeholders "
        "(game/assets, manifest origin 'human', procedural placeholder generator) and images computed from them; the anime "
        "illustration is from the allow-listed teaching set. Every count, size and setting is read from the repository at "
        "build time: manifest.json, .import sidecars, project.godot, scenes and workflows. No game data is changed."),
                  refs=("T", "AP"))
    for j, c in enumerate(["strike.png", "parry.png", "focus.png", "tempt.png", "anchor.png"]):
        game_pic(s, f"assets/cards/{c}", 0.6 + j * 1.5, 2.35, 1.35, 2.16)
    game_pic(s, "assets/enemies/e3_twin_blades_sprite.png", 8.2, 2.35, 1.35, 2.16, bg="34445F")
    pic(s, "anime_color", 10.0, 2.35, 2.75, 2.16)
    acard(s, 0.6, 4.85, 6.0, 1.7, "Readable at game scale", "Card at frame size, sprite on a shared baseline, background behind the UI", bs=12.5)
    acard(s, 6.75, 4.85, 6.0, 1.7, "Predictable in the engine", "Manifest, import settings, tier and provenance travel with the pixels", accent=AMBER, bs=12.5)

    D.agenda_slide("Seven sections from candidate to build", "Each section ends at a check the build can run or a person can sign",
                   "Sections follow one asset's path: contract, card or sprite specifics, texture budget, scene placement, "
                   "integration and QA. Visual-lab slides use real repository assets and computed figures.")

    s = D.opening("An asset's path into the game", "From an approved image to a registered, imported, gated file", notes=(
        "Lifecycle summarised from docs/design/art_pipeline_v0.md and the asset validator. Generation and approval are the "
        "owner's; registration happens after generation, with the .import sidecar committed alongside the PNG; the "
        "validator runs in CI."), refs=("AP",))
    steps = [("Desk keep", "owner, 1–5 score", "amber"), ("Copy to game/assets", "ship size PNG", "dim"), ("manifest.json entry", "kind, status, origin, tier", "teal"),
             ("Godot import", ".import sidecar", "teal"), ("Scene check", "frame, baseline, filter", "violet"), ("Validator + CI", "enums, provenance, T2", "solid")]
    for j, (t, sub, k) in enumerate(steps):
        x, y = 0.6 + (j % 3) * 4.15, 2.45 + (j // 3) * 2.05
        node(s, x, y, 3.7, 1.25, t, kind=k, size=15, sub=sub)
        if j % 3 < 2:
            arr(s, x + 3.7, y + 0.62, x + 4.15, y + 0.62, color=MUTED, w=1.75)
    arr(s, 10.85, 3.7, 10.85, 3.95, color=MUTED, w=1.75)
    box(s, 2.45, 3.95, 8.45, 0.01, fill=MUTED, line=None, rounded=False)
    arr(s, 2.45, 3.95, 2.45, 4.5, color=MUTED, w=1.75)
    text(s, 0.6, 6.1, 12.1, 0.4, "Nothing enters game/ without the owner's keep; nothing ships without the validator.", size=13, color=AMBER)

    # ================================================================ 01 / CONTRACT
    s = D.slide(CT, "An asset is a manifest row plus pixels", "Real entry from game/data/assets/manifest.json", notes=(
        "The row is read from the manifest at build time. Validator enums (game/tools/validate_assets.cpp): kind ∈ card_art, "
        "enemy_art, background, ui, icon, tile; status ∈ placeholder, production_ready; origin ∈ human, ai_generated, "
        "human_ai_assisted; tier ∈ T0, T1, T2. AI origins also need tool, model, model_licence, model_source and "
        "seed_or_prompt_ref."), refs=("AP",), lab=True)
    row = next(a for a in man if a["id"] == "card.strike.art")
    box(s, 0.6, 2.3, 6.3, 4.25, fill="0B1220", line=LINE)
    mono(s, 0.8, 2.42, 6.0, 4.1, ["{"] + [f'  "{k}": {json.dumps(v)[:44]}{"…" if len(json.dumps(v)) > 44 else ""},' for k, v in row.items()] + ["}"], size=11.5)
    table(s, 7.2, 2.3, 5.55, [1.5, 4.05], [
        ["Field", "Allowed values (validator)"],
        ["kind", "card_art, enemy_art, background, ui, icon, tile"],
        ["status", "placeholder, production_ready"],
        ["origin", "human, ai_generated, human_ai_assisted"],
        ["tier", "T0, T1, T2 (T2 needs depot dlc)"],
        ["AI extra", "tool, model, model_licence, model_source, seed_or_prompt_ref"],
    ], rowh=0.7, size=11.5)

    s = D.slide(CT, "What ships today", "Computed from the manifest and the files it points to", notes=(
        f"Counts by kind from manifest.json ({len(man)} entries). Every entry is currently status 'placeholder', origin "
        "'human' (procedural placeholder generator) and tier T0. Disk size is the PNG on disk; RGBA8 is width × height × 4 "
        "bytes, the in-memory size with lossless import and no mipmaps (the current import setting)."), refs=("T",), lab=True)
    kinds = {}
    for a in man:
        p = GAME / a["path"].replace("res://", "")
        if p.suffix != ".png" or not p.exists():
            continue
        im = Image.open(p)
        k = kinds.setdefault(a["kind"], [0, 0, 0])
        k[0] += 1
        k[1] += p.stat().st_size
        k[2] += im.size[0] * im.size[1] * 4
    ks = sorted(kinds)
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 2.25, 7.8, 4.4, cats=[f"{k} ({kinds[k][0]})" for k in ks],
          series=[("PNG on disk (MiB)", tuple(round(kinds[k][1] / 2 ** 20, 2) for k in ks)),
                  ("RGBA8 in memory (MiB)", tuple(round(kinds[k][2] / 2 ** 20, 1) for k in ks))],
          colors=[TEAL, AMBER], labels=True, lblfmt="0.0", numfmt="0", gap=60)
    status = {(a["status"], a["origin"], a["tier"]) for a in man}
    acard(s, 8.7, 2.3, 4.05, 2.1, "Status today", "\n".join(f"{st} • {o} • {t}" for st, o, t in sorted(status)), bs=12.5)
    tot_d, tot_m = sum(v[1] for v in kinds.values()), sum(v[2] for v in kinds.values())
    acard(s, 8.7, 4.55, 4.05, 2.05, "Ratio", f"{tot_m / 2 ** 20:.0f} MiB in memory from {tot_d / 2 ** 20:.1f} MiB of PNG ({tot_m / tot_d:.0f}×)",
          accent=AMBER, bs=12.5)

    s = D.slide(CT, "Provenance travels with an AI asset", "What the validator demands when origin is not 'human'", notes=(
        "From validate_assets.cpp: ai_generated and human_ai_assisted entries need tool, model, model_licence, model_source "
        "and seed_or_prompt_ref; a LoRA needs lora_licence and lora_source; an unknown licence needs a non-empty "
        "production_blocker; a production_ready asset may not carry a blocker; a T2 asset outside depot 'dlc' fails."),
                refs=("AP",), lab=True)
    rules = [("origin is ai_* ?", "require tool, model, model_licence, model_source, seed_or_prompt_ref"),
             ("lora field present?", "require lora_licence, lora_source"),
             ("licence 'unknown'?", "require production_blocker (non-empty)"),
             ("status production_ready?", "must have no production_blocker"),
             ("tier T2?", "must have depot = dlc")]
    for j, (q, a) in enumerate(rules):
        y = 2.3 + j * 0.85
        node(s, 0.6, y, 4.2, 0.66, q, kind="dim", size=13)
        arr(s, 4.8, y + 0.33, 5.5, y + 0.33, color=AMBER, w=1.75)
        node(s, 5.5, y, 7.25, 0.66, a, kind="amber", size=12.5)
    text(s, 0.6, 6.6 - 0.25, 12.1, 0.3, "Runs as rp_validate_assets in local CI; a failing manifest blocks the build.", size=12, color=MUTED)

    s = D.slide(CT, "Stable IDs keep regenerated art from breaking the game", "Real IDs follow <family>.<name>.<role>", notes=(
        "IDs are read from the manifest. Scenes and data refer to IDs and res:// paths; regenerating artwork should replace "
        "the pixels behind a stable ID, never introduce a new ID for the same role. Prompt files reuse the manifest id as "
        "asset_id, so provenance rows join directly to manifest entries."), refs=("AP",))
    ids = [a["id"] for a in man if a["id"].startswith("enemy.e2")] + ["card.strike.art", "background.fight_arena.art"]
    table(s, 0.6, 2.3, 7.4, [3.8, 1.5, 2.1], [["Manifest id", "Kind", "File"]] +
          [[i, next(a["kind"] for a in man if a["id"] == i), next(a["path"] for a in man if a["id"] == i).split("/")[-1]] for i in ids],
          rowh=0.55, size=12)
    for j, role in enumerate(["art", "character", "sprite"]):
        rel = {"art": "assets/enemies/e2_street_duelist.png", "character": "assets/characters/e2_street_duelist.png",
               "sprite": "assets/enemies/e2_street_duelist_sprite.png"}[role]
        game_pic(s, rel, 8.3 + j * 1.5, 2.3, 1.35, 2.16, label=role, bg="34445F" if role == "sprite" else None)
    acard(s, 8.3, 5.0, 4.45, 1.55, "Rule", "Same id, new pixels • asset_id in the prompt = manifest id", accent=AMBER, bs=12.5)

    # ================================================================ 02 / CARDS
    P = prompts()
    fam = {}
    for p in P:
        fam.setdefault(p["workflow"], (p["width"], p["height"], p.get("ship_width"), p.get("ship_height")))
    s = D.slide(CA, "Four asset families, four workflows", "Base and ship sizes from the prompt files; stages from the workflows",
                notes=("Read at build time from prompts/*.json and workflows/*.json. Character cards and sprites share the card's "
                       "base and ship size; the sprite workflow adds background removal; backgrounds generate wide and ship at "
                       "1920×1080."), refs=("AP",), lab=True)
    rows = [["Workflow", "Base", "Ship", "Detailers", "Alpha"]]
    for w in ["card_art", "character_card", "enemy_sprite", "background"]:
        d = workflow(w)
        b = fam[w]
        det = "on" if d["stage_defaults"].get("face_detail") else "off"
        rows.append([w, f"{b[0]}×{b[1]}", f"{b[2]}×{b[3]}", det, ("yes", TEAL) if "remove_background" in d["pipeline"] else ("no", MUTED)])
    table(s, 0.6, 2.3, 12.15, [3.0, 2.3, 2.3, 2.2, 2.35], rows, rowh=0.62, size=13)
    acard(s, 0.6, 5.65, 12.15, 0.95, "Read", "Same 360 × 576 canvas for card art, character cards and sprites → one frame, one baseline, one atlas cell",
          accent=AMBER, bs=12.5, hs=11)

    s = D.slide(CA, "The shipped card set at a glance", f"All {len(cards)} card PNGs in game/assets/cards (T0 placeholders)", notes=(
        "Contact sheet of the repository's shipped placeholder card art, placed unchanged. These are procedural emblems, not "
        "final anime illustrations; they are useful here because they are the real files the game loads today."), refs=("T",))
    per_row = 10
    for j, c in enumerate(cards[:20]):
        x, y = 0.6 + (j % per_row) * 1.22, 2.3 + (j // per_row) * 2.05
        game_pic(s, f"assets/cards/{c}", x, y, 1.1, 1.76, border=False)
        text(s, x - 0.05, y + 1.78, 1.2, 0.22, c[:-4].replace("_", " "), size=8.5, color=MUTED, align="c")
    text(s, 0.6, 6.45, 12.1, 0.3, f"Showing 20 of {len(cards)}. Each is 360 × 576 RGBA.", size=11, color=MUTED, italic=True)

    ratios = [(h, fw * h / vh / 360) for h in (720, 1080, 1440, 2160)]
    s = D.slide(CA, "How big is a card on screen?", f"Computed: frame minimum {fw}×{fh} on a {vw}×{vh} canvas_items viewport",
                notes=(f"card_frame.tscn sets custom_minimum_size {fw}×{fh}; project.godot uses a {vw}×{vh} viewport with "
                       "stretch mode canvas_items, so the frame scales with window height. Displayed width = "
                       f"{fw} × window height ÷ {vh}; ratio = displayed width ÷ 360 px of art. Below 1.0 the GPU is minifying "
                       "the art; that is where filtering and mipmaps matter. The art area inside the frame is smaller still."),
                refs=("CI", "T"), lab=True)
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 2.25, 7.8, 4.4, cats=[f"{h}p" for h, _ in ratios],
          series=[("displayed width ÷ art width", tuple(round(r, 2) for _, r in ratios))], colors=[TEAL], labels=True, lblfmt="0.00",
          numfmt="0.0", yt="scale", gap=70)
    acard(s, 8.7, 2.3, 4.05, 2.1, f"At {vh}p", f"{fw} px wide frame shows 360 px art at {ratios[0][1]:.2f}× — {1 / ratios[0][1]:.1f}× minification", bs=12.5)
    acard(s, 8.7, 4.55, 4.05, 2.05, "Implication", "Most players see cards minified\nFiltering decides how they look", accent=AMBER, bs=12.5)

    card = "assets/cards/focus.png"
    src = game_image(card).convert("RGBA")
    tw, th = fw, fh
    near = src.resize((tw, th), Image.NEAREST)
    bil = src.resize((tw * 2, th * 2), Image.NEAREST).reduce(2)
    box_ = src.resize((tw, th), Image.BOX)
    s = D.slide(CA, "Nearest filtering on minified art: a simulation", f"project.godot sets default_texture_filter={tf} (Nearest); imports have no mipmaps",
                notes=(f"Real settings: rendering/textures/canvas_textures/default_texture_filter={tf} in project.godot (0 = Nearest in "
                       "Godot 4; the engine default is Linear) and mipmaps/generate=false in every .import file. The panels simulate "
                       f"the {card.split('/')[-1]} card drawn at the frame's {tw}×{th}: point sampling (Nearest), a 2×2-tap "
                       "approximation of Linear without mipmaps, and an area average approximating Linear with mipmaps. Each panel "
                       "is the centre 64 × 64 px of the downscaled card enlarged ×4 with nearest so pixels are visible. Simulation "
                       "with Pillow, not an engine capture. Nearest is "
                       "right for pixel art; anime art usually wants Linear and, when heavily minified, mipmaps — an owner decision."),
                refs=("CI", "T"), lab=True)
    cx, cy = tw // 2, th // 2 - 30
    for j, (im, lab) in enumerate([(near, "Nearest (current)"), (bil, "Linear, no mipmaps (≈)"), (box_, "Linear + mipmaps (≈)")]):
        big = im.crop((cx - 32, cy - 32, cx + 32, cy + 32)).resize((256, 256), Image.NEAREST)
        derived_pic(s, card, big, 0.6 + j * 2.75, 2.6, 2.55, 2.55, label=lab + " • centre ×4")
    game_pic(s, card, 0.6, 5.55, 0.6, 0.96, border=False)
    text(s, 1.3, 5.75, 7.0, 0.6, f"{card.split('/')[-1]} at {tw}×{th} (frame minimum); crops enlarged ×4", size=11, color=MUTED)
    acard(s, 8.95, 2.3, 3.8, 2.1, "Current", f"filter {tf} (Nearest)\nmipmaps off\nlossless import", accent=ROSE, bs=12.5)
    acard(s, 8.95, 4.55, 3.8, 2.05, "Owner question", "Linear for anime cards?\nMipmaps for minified ones?", accent=AMBER, bs=12.5)

    s = D.slide(CA, "Grayscale test: does function survive without colour?", "Computed from the shipped cards with a luminance conversion",
                notes=("Derived images: Pillow's ITU-R 601 luminance conversion of real card PNGs. Players with colour-vision "
                       "differences, small displays and quick glances all rely on value and shape. If two card functions become "
                       "indistinguishable in grayscale, change the emblem shape or value contrast, not only the hue."), lab=True)
    picks = ["strike.png", "block.png", "weak.png", "recover.png", "tempt.png"]
    fn = {a["path"].split("/")[-1]: (re.findall(r"\((\w+)\)", a["notes"]) or ["—"])[0] for a in man}
    for j, c in enumerate(picks):
        x = 0.6 + j * 2.45
        game_pic(s, f"assets/cards/{c}", x, 2.3, 1.05, 1.7, border=False)
        derived_pic(s, f"assets/cards/{c}", ImageOps.grayscale(game_image(f"assets/cards/{c}").convert("RGB")), x + 1.15, 2.3, 1.05, 1.7, border=False)
        text(s, x, 4.05, 2.2, 0.3, f"{c[:-4]} • {fn.get(c, '—')}", size=11, color=TXT, align="c")
    acard(s, 0.6, 4.7, 12.15, 1.85, "Card grammar", "Attack: directional, diagonal shapes • Defense: enclosing shapes • Debuff / heal / allure: distinct central symbol "
          "• Same frame and line weight across the family", accent=AMBER, bs=13)

    s = D.slide(CA, "Keep lettering and rules out of the art", "Card text is localised UI, not pixels", notes=(
        "The style prefix already asks for 'no text, no border, no watermark'. AGENTS.md requires every player-facing string "
        "to be a key in game/i18n/strings.csv; card names and rules render in the frame's labels (font sizes 11–18 in "
        "card_frame.tscn). Generated lettering cannot be translated, read at small sizes, or fixed without regenerating."),
                refs=("AP",))
    game_pic(s, "assets/cards/strike.png", 0.6, 2.3, 2.6, 4.2)
    for j, (h, b, c) in enumerate([("Art", "Emblem or illustration only\nNo glyphs, numbers, borders", TEAL),
                                   ("Frame (scene)", "Name, cost, rules text from strings.csv keys\nFont sizes set in card_frame.tscn", AMBER),
                                   ("Why", "Localisation, readability at 140 px, editable balance numbers", VIOLET)]):
        acard(s, 3.5 + j * 3.1, 2.3, 2.95, 4.2, h, b, accent=c, bs=12.5)

    # ================================================================ 03 / SPRITES
    fb = {n: feet(f"assets/enemies/{n}_sprite.png") for n in SPRITES}
    bottoms = [fb[n][3] for n in SPRITES]
    s = D.slide(SP, "Sprite baselines: the feet must not swim", "Measured from the shipped sprites: bottom of opaque pixels (alpha > 128)",
                notes=("Computed from game/assets/enemies/*_sprite.png: the lowest row with alpha above 128 in each 360 × 576 "
                       f"canvas. The four sprites end at y = {', '.join(map(str, bottoms))}: a {max(bottoms) - min(bottoms)} px spread. If "
                       "the arena places sprites by canvas bottom, their feet sit at different heights. Either normalise the "
                       "baseline in the art (one shared y) or store a per-sprite pivot offset and apply it in the scene."),
                refs=("S",), lab=True)
    strip = Image.new("RGB", (360 * 4 + 30, 576), (17, 24, 39))
    for j, n in enumerate(SPRITES):
        sp = game_image(f"assets/enemies/{n}_sprite.png").convert("RGBA")
        cell = Image.new("RGBA", sp.size, (32, 43, 64, 255))
        cell.alpha_composite(sp)
        strip.paste(cell.convert("RGB"), (j * 370, 0))
    dr = ImageDraw.Draw(strip)
    for j, n in enumerate(SPRITES):
        y = fb[n][3]
        dr.line([(j * 370, y), (j * 370 + 359, y)], fill=(236, 145, 187), width=3)
    ref = max(bottoms)
    dr.line([(0, ref), (strip.size[0], ref)], fill=(101, 216, 208), width=1)
    derived_pic(s, "assets/enemies/e1_sparring_partner_sprite.png", strip, 0.6, 2.3, 8.0, 3.2)
    table(s, 8.9, 2.3, 3.85, [2.45, 1.4], [["Sprite", "Feet y"]] + [[n.replace("_", " "), str(fb[n][3])] for n in SPRITES], rowh=0.55, size=12)
    acard(s, 0.6, 5.8, 12.15, 0.8, "Fix", f"One shared baseline (e.g. y = {ref}) or a pivot offset per sprite • pink = each sprite's feet, teal = lowest",
          accent=AMBER, bs=12, hs=11)

    part = {}
    for n in SPRITES:
        a = game_image(f"assets/enemies/{n}_sprite.png").getchannel("A")
        h = a.histogram()
        tot = sum(h)
        part[n] = (h[0] / tot * 100, sum(h[1:255]) / tot * 100, h[255] / tot * 100)
    s = D.slide(SP, "Soft alpha: why trimming by ‘alpha > 0’ fails", "Computed alpha histogram: most sprite pixels are partially transparent", notes=(
        "Computed from the sprites' alpha channels (percent of the 360 × 576 canvas). Almost no pixel is fully transparent: "
        "a faint backdrop glow and ground shadow cover nearly the whole canvas at low alpha, and the alpha > 8 bounding box "
        "spans the full width, so auto-trimming at alpha > 0 does not shrink the canvas at all. That glow also darkens "
        "or tints whatever is behind the sprite in the arena. Choose a trim threshold deliberately, store the trim offset with the frame, and keep "
        "soft ground shadows as a separate sprite if they must not affect bounds."), refs=("T",), lab=True)
    chart(s, XL_CHART_TYPE.BAR_STACKED, 0.6, 2.25, 7.8, 4.4, cats=[n.replace("_", " ") for n in SPRITES],
          series=[("transparent (α = 0)", tuple(round(part[n][0], 1) for n in SPRITES)),
                  ("partial (0 < α < 255)", tuple(round(part[n][1], 1) for n in SPRITES)),
                  ("opaque (α = 255)", tuple(round(part[n][2], 1) for n in SPRITES))],
          colors=[MUTED, AMBER, TEAL], labels=True, lblfmt="0", numfmt="0", gap=50, overlap=100, ymax=100)
    b8 = feet("assets/enemies/e1_sparring_partner_sprite.png", 8)
    acard(s, 8.7, 2.3, 4.05, 2.1, "e1 bounds", f"α > 128: {fb['e1_sparring_partner']}\nα > 8: {b8}", bs=12)
    acard(s, 8.7, 4.55, 4.05, 2.05, "Practice", "Trim at a chosen α\nStore offsets with frames\nShadows as their own sprite", accent=AMBER, bs=12.5)

    s = D.slide(SP, "Check alpha on several backgrounds", "Computed composites of a shipped sprite", notes=(
        "Derived images: the e3 sprite composited on dark, light and saturated fills and on a crop of the shipped arena "
        "background. Fringes, halos and missing gaps that a checkerboard hides show up on at least one of these. "
        "Background removal (BiRefNet in the sprite workflow) is where hair gaps and thin blades go missing."), refs=("BR", "T"), lab=True)
    rel = "assets/enemies/e3_twin_blades_sprite.png"
    arena = game_image("assets/backgrounds/fight_arena.png").convert("RGB")
    aw, ah = arena.size
    crop = arena.crop((aw // 2 - 300, ah - 960, aw // 2 + 300, ah)).resize((360, 576))
    sp = game_image(rel).convert("RGBA")
    ar = crop.convert("RGBA")
    ar.alpha_composite(sp)
    for j, (im, lab) in enumerate([(on_bg(rel, (17, 24, 39, 255)), "dark"), (on_bg(rel, (238, 238, 238, 255)), "light"),
                                   (on_bg(rel, (162, 79, 144, 255)), "saturated"), (ar.convert("RGB"), "arena")]):
        derived_pic(s, rel, im, 0.6 + j * 3.1, 2.3, 2.85, 3.7, label=lab)
    text(s, 0.6, 6.35, 12.1, 0.3, "Accept only after all four look right — then check in the actual arena scene.", size=12.5, color=AMBER)

    s = D.slide(SP, "Choose animation effort by gameplay value", "A deckbuilder can use limited motion well", notes=(
        "Animation ideas, not a required state inventory. Avoid generating every frame independently: identity and linework "
        "drift between frames. Paint keyframes, animate approved layered cut-outs, or use engine tweens for squash, bob and "
        "flash. Memory per frame is computed for the shipped 360 × 576 RGBA canvas."), refs=("S",), lab=True)
    fb_ = 360 * 576 * 4 / 2 ** 20
    table(s, 0.6, 2.3, 12.15, [2.2, 3.4, 1.4, 2.4, 2.75], [
        ["State", "Approach", "Frames", "RGBA8 memory", "Cheaper alternative"],
        ["Idle", "Subtle breathing loop", "6", f"{6 * fb_:.1f} MiB", "Engine bob tween: 0"],
        ["Attack", "Anticipation → impact → recover", "8", f"{8 * fb_:.1f} MiB", "3 key poses + tween"],
        ["Hit", "Short recoil + flash", "4", f"{4 * fb_:.1f} MiB", "Shader flash + shake"],
        ["Defeat", "Fall or fade", "6", f"{6 * fb_:.1f} MiB", "Fade tween: 0"],
    ], rowh=0.62, size=12.5)
    acard(s, 0.6, 5.55, 12.15, 1.0, "Budget", f"Per enemy, all four states ≈ {24 * fb_:.0f} MiB uncompressed; × 4 enemies ≈ {96 * fb_:.0f} MiB",
          accent=AMBER, bs=12.5, hs=11)

    s = D.slide(SP, "Frames → milliseconds", "Computed: frame time at common animation rates", notes=(
        "Duration = frames ÷ rate. Anime-style game animation commonly holds drawings for 2 or 3 display frames (12 or 8 "
        "drawings per second at 24 fps) while the game renders at 60 fps. Godot's SpriteFrames stores a per-animation FPS "
        "and per-frame durations."), refs=("S", "KA"), lab=True)
    rates = [8, 12, 24, 60]
    fr = [1, 3, 6, 12]
    rows = [["Frames"] + [f"@ {r} fps" for r in rates]] + [[str(f)] + [f"{1000 * f / r:.0f} ms" for r in rates] for f in fr]
    table(s, 0.6, 2.3, 7.4, [1.4, 1.5, 1.5, 1.5, 1.5], rows, rowh=0.62, size=13)
    acard(s, 8.3, 2.3, 4.45, 2.0, "Impact reads at", "~100–200 ms of hold after contact (heuristic)", bs=12.5)
    acard(s, 8.3, 4.45, 4.45, 2.1, "Export", "Krita: PNG image sequence\nGodot: SpriteFrames or sheet\nTiming in the engine", accent=AMBER, bs=12.5)

    s = D.slide(SP, "Export a sequence before packing", "Keep frame order and timing explicit", notes=(
        "Krita documents PNG image-sequence export; Godot supports AnimatedSprite2D with individual frames or sprite "
        "sheets. Video exports do not reliably preserve alpha or provide game-ready frame metadata. Keep the layered master "
        "and the exported frames separate."), refs=("KA", "S"))
    for j, (t, sub, k) in enumerate([("Layered KRA", "keys + in-betweens", "amber"), ("PNG sequence", "fixed canvas, α", "teal"),
                                     ("Inspect frames", "baseline, gaps, drift", "violet"), ("SpriteFrames", "fps + per-frame time", "teal"),
                                     ("Scene check", "arena, 720p", "solid")]):
        node(s, 0.6 + j * 2.47, 2.4, 2.2, 1.05, t, kind=k, size=14, sub=sub)
        if j < 4:
            arr(s, 2.8 + j * 2.47, 2.92, 3.07 + j * 2.47, 2.92, color=MUTED, w=1.5)
    acard(s, 0.6, 3.85, 6.0, 2.7, "Keep fixed", "One canvas size for every frame\nOne baseline / pivot\nFrame names with zero-padded index", bs=12.5)
    acard(s, 6.75, 3.85, 6.0, 2.7, "Never", "Auto-crop frames independently\nExport video for game frames\nOverwrite the layered master", accent=ROSE, bs=12.5)
