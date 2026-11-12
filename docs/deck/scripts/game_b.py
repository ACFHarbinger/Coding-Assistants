"""Anime game-asset delivery, part B: 04 Textures, 05 Scenes, 06 Integration, 07 QA, closing."""
import glob
import math
import re

from PIL import Image
from pptx.enum.chart import XL_CHART_TYPE

from game_a import card_frame_min, project_setting
from kit import GAME, acard, asset_manifest, game_pic, import_params, num, pic
from lib import AMBER, CARD, LINE, MUTED, ROSE, TEAL, TXT, VIOLET, arr, box, chart, node, table, text

TX, SC, IN, QA = "04 / TEXTURES", "05 / SCENES", "06 / INTEGRATION", "07 / QA"


def scene_bands(path="scenes/battle/grey_box_fight.tscn", names=("Header", "Enemies", "AllureRail", "HudStrip", "Hand")):
    """offset_top/offset_bottom of top-anchored children of Root, plus Root's own margin."""
    txt = (GAME / path).read_text()
    blocks = re.split(r"\n(?=\[node )", txt)
    get = {}
    for b in blocks:
        m = re.match(r'\[node name="(\w+)"', b)
        if m:
            get[m.group(1)] = {k: float(v) for k, v in re.findall(r"^(offset_\w+) = (-?[\d.]+)", b, re.M)}
    margin = get["Root"].get("offset_top", 0)
    return margin, [(n, margin + get[n].get("offset_top", 0), margin + get[n].get("offset_bottom", 0)) for n in names if n in get]


def build(D):
    cards = sorted(glob.glob(str(GAME / "assets/cards/*.png")))
    n_cards = len(cards)
    cw, ch = Image.open(cards[0]).size
    vw, vh = int(project_setting("window/size/viewport_width")), int(project_setting("window/size/viewport_height"))
    rgba = cw * ch * 4

    # ================================================================ 04 / TEXTURES
    s = D.slide(TX, "Texture memory is not PNG file size", f"Computed per {cw} × {ch} card for Godot's compression modes", notes=(
        "Lossless and Lossy imports store compressed files on disk but upload RGBA8 to the GPU (4 bytes per pixel). VRAM "
        "Compressed uses a GPU block format (BPTC/BC7 or S3TC on desktop, ETC2/ASTC on mobile): 8 bits per pixel for RGBA. "
        "Basis Universal transcodes to such a format at load. A full mip chain adds about one third. Exact totals depend on "
        "alignment and residency; these are per-texture estimates. The repo imports every texture Lossless with no mipmaps."),
                refs=("T",), lab=True)
    modes = [("Lossless / Lossy (current)", rgba), ("+ mipmaps", rgba * 4 / 3), ("VRAM compressed (8 bpp)", cw * ch), ("+ mipmaps", cw * ch * 4 / 3)]
    chart(s, XL_CHART_TYPE.BAR_CLUSTERED, 0.6, 2.25, 7.8, 4.4, cats=[m[0] for m in modes][::-1],
          series=[("KiB per card in GPU memory", tuple(round(m[1] / 1024) for m in modes)[::-1])], colors=[TEAL], labels=True,
          lblfmt="#,##0", numfmt="#,##0", gap=45)
    acard(s, 8.7, 2.3, 4.05, 2.1, f"All {n_cards} cards", f"RGBA8: {n_cards * rgba / 2 ** 20:.1f} MiB\nVRAM compressed: {n_cards * cw * ch / 2 ** 20:.1f} MiB", bs=13)
    acard(s, 8.7, 4.55, 4.05, 2.05, "Trade-off", "Block compression can band gradients and soften line art — A/B at frame size", accent=AMBER, bs=12)

    s = D.slide(TX, "Atlas packing: padding is part of the asset", f"Computed for {n_cards} cards of {cw} × {ch}", notes=(
        "cells per atlas = floor(A ÷ (w + 2p)) × floor(A ÷ (h + 2p)) for padding p per side; utilisation = card pixels ÷ total "
        "atlas pixels. Padding (and edge extrusion) protects neighbours when sampling with linear filtering or mipmaps. The "
        "repo currently loads cards as individual textures; this is a planning table, not a recommendation to atlas them."),
                refs=("T",), lab=True)
    rows = [["Atlas", "Padding / side", "Cards per atlas", "Atlases", "Utilisation"]]
    for A in (2048, 4096):
        for p in (2, 8):
            per = (A // (cw + 2 * p)) * (A // (ch + 2 * p))
            na = math.ceil(n_cards / per)
            rows.append([f"{A}²", f"{p} px", str(per), str(na), f"{n_cards * cw * ch / (na * A * A):.0%}"])
    table(s, 0.6, 2.3, 7.6, [1.3, 1.6, 1.7, 1.3, 1.7], rows, rowh=0.6, size=13)
    for i in range(5):
        for j in range(3):
            box(s, 8.6 + i * 0.8, 2.4 + j * 1.25, 0.7, 1.12, fill=CARD, line=AMBER, lw=1.0, rounded=False)
    text(s, 8.6, 6.2, 4.15, 0.3, "2048² at 2 px padding: 5 × 3 cells", size=11, color=MUTED, align="c")

    p = import_params("assets/cards/strike.png")
    s = D.slide(TX, "fix_alpha_border: why transparent pixels need colour", "A real import flag, on for every asset in this repo",
                notes=(f"From the .import sidecars: process/fix_alpha_border={p.get('process/fix_alpha_border')}, "
                       f"process/premult_alpha={p.get('process/premult_alpha')}. Fully transparent pixels still carry RGB values; "
                       "linear filtering blends them into visible edges. Fix alpha border copies neighbouring opaque colour into "
                       "transparent pixels so edges do not pick up a dark (or white) fringe. With Nearest filtering the effect is "
                       "invisible; switching cards or sprites to Linear makes it matter."), refs=("T",), lab=True)
    for j, (t, k, sub) in enumerate([("Opaque edge pixel", "teal", "hair colour"), ("Transparent neighbour", "dim", "RGB = black, α = 0"),
                                     ("Linear filter blends", "rose", "dark fringe"), ("fix_alpha_border", "solid", "neighbour RGB = hair, α = 0")]):
        node(s, 0.6 + j * 3.1, 2.4, 2.8, 1.0, t, kind=k, size=14, sub=sub)
        if j < 3:
            arr(s, 3.4 + j * 3.1, 2.9, 3.7 + j * 3.1, 2.9, color=MUTED, w=1.5)
    table(s, 0.6, 3.85, 12.15, [4.0, 2.4, 5.75], [
        ["Import parameter", "Value", "Meaning"],
        ["compress/mode", p.get("compress/mode", "?") + " (Lossless)", "PNG-like on disk, RGBA8 in GPU memory"],
        ["mipmaps/generate", p.get("mipmaps/generate", "?"), "No smaller copies for minification"],
        ["process/fix_alpha_border", p.get("process/fix_alpha_border", "?"), "Bleed edge colour into transparent pixels"],
        ["process/premult_alpha", p.get("process/premult_alpha", "?"), "Straight alpha kept"],
    ], rowh=0.52, size=12.5)

    tf = project_setting("textures/canvas_textures/default_texture_filter")
    s = D.slide(TX, "Filtering is a project decision, not an import checkbox", "Godot 4 sets it on CanvasItem / project settings",
                notes=(f"project.godot: rendering/textures/canvas_textures/default_texture_filter={tf}. In Godot 4, filtering is a "
                       "CanvasItem property (texture_filter) with a project-wide default, not the old Godot 3 import 'filter' flag. "
                       "Nearest is right for pixel art; smooth anime art displayed below 1:1 usually wants Linear, and Linear "
                       "with mipmaps when strongly minified (mipmaps must also be generated on import). Decide per node type, "
                       "test at 720p and 1440p."), refs=("CI", "T"))
    table(s, 0.6, 2.3, 12.15, [2.7, 3.2, 3.1, 3.15], [
        ["Asset", "Displayed at", "Suggested test", "Needs"],
        ["Cards (hand)", "0.39–0.78× (720p–1440p)", "Linear vs Nearest", "mipmaps if Linear Mipmap"],
        ["Enemy sprites", "Scene-dependent", "Linear", "fix_alpha_border (on)"],
        ["Backgrounds", f"{vh / 1080:.2f}× at {vh}p", "Linear", "—"],
        ["Pixel-art UI icons", "Integer scales", "Nearest", "Integer scaling"],
    ], rowh=0.62, size=12.5)
    acard(s, 0.6, 5.55, 12.15, 1.0, "Current", f"default_texture_filter = {tf} (Nearest) • mipmaps off on every import → an owner decision to revisit with the art",
          accent=AMBER, bs=12.5, hs=11)

    # ================================================================ 05 / SCENES
    margin, bands = scene_bands()
    s = D.slide(SC, "Backgrounds support the combat read", f"Real layout bands of grey_box_fight.tscn over the shipped arena ({vw}×{vh})",
                notes=("Bands are parsed from game/scenes/battle/grey_box_fight.tscn: Root has a "
                       f"{margin:.0f} px margin and top-anchored children with these offsets (viewport pixels): "
                       + "; ".join(f"{n} {a:.0f}–{b:.0f}" for n, a, b in bands)
                       + ". The background is the shipped fight_arena.png (1920×1080, shown at 0.67× on the 720p viewport). Keep "
                         "detail out of the hand band and behind the enemy row; never bake UI text or indicators into the art."),
                refs=("T", "AP"), lab=True)
    X, Y, W = 0.6, 2.3, 7.6
    H = W * vh / vw
    game_pic(s, "assets/backgrounds/fight_arena.png", X, Y, W, H, border=True)
    cols = {"Header": MUTED, "Enemies": ROSE, "AllureRail": VIOLET, "HudStrip": AMBER, "Hand": TEAL}
    for n, a, b in bands:
        box(s, X + W * margin / vw, Y + H * a / vh, W * (vw - 2 * margin) / vw, H * (b - a) / vh, fill=None, line=cols[n], lw=1.5, rounded=False)
        text(s, X + W * margin / vw + 0.05, Y + H * a / vh + 0.01, 2.0, 0.25, n, size=9.5, color=cols[n], bold=True)
    table(s, 8.5, 2.3, 4.25, [2.0, 2.25], [["Band", "Viewport px"]] + [[n, f"{a:.0f}–{b:.0f}"] for n, a, b in bands], rowh=0.5, size=12)
    acard(s, 8.5, 5.45, 4.25, 1.1, "Rule", "Quiet value behind Hand and Enemies", accent=AMBER, bs=12.5, hs=11)

    s = D.slide(SC, "Parallax: paint what the layers will reveal", "Separate depth planes; extend hidden areas", notes=(
        "Suggested layer plan for an anime background if parallax is used (the current arena is a single image). Each plane "
        "must extend beyond the frame by the maximum parallax offset, and areas behind foreground props must be painted, "
        "because movement reveals them. Keep the midground behind characters lowest in contrast."), refs=("T",), lab=True)
    planes = [("Sky / far", 0.15, "8798C2"), ("Distant set", 0.35, "6773A6"), ("Midground (behind fighters)", 0.6, "455779"),
              ("Foreground accents (edges)", 1.0, "34445F")]
    for j, (t, f, c) in enumerate(planes):
        y = 2.35 + j * 0.95
        box(s, 0.6 + j * 0.3, y, 7.0, 0.75, fill=c, line=LINE, rounded=False)
        text(s, 0.8 + j * 0.3, y + 0.2, 4.5, 0.35, t, size=13.5, color=TXT, bold=True)
        text(s, 5.6 + j * 0.3, y + 0.2, 1.9, 0.35, f"speed {f:g}×", size=12, color=TXT, align="r")
    pic(s, "stylized_landscape", 8.6, 2.35, 4.15, 3.65, label="Stylised reference (teaching image)")
    text(s, 0.6, 6.3, 12.1, 0.3, "Overscan per plane = max camera offset × plane speed; paint behind every foreground prop.", size=12, color=AMBER)

    s = D.slide(SC, "VFX: silhouette, timing, then polish", "Keep impact readable without hiding the game state", notes=(
        "Illustrative timing at 60 fps; durations computed from frame counts. Effects are presentation only: combat results "
        "come from rules_core, never from the effect. Avoid full-screen flashes (photosensitivity) and effects that cover "
        "the hand band or enemy intent."), refs=("S",), lab=True)
    ph = [("Anticipation", 6, TEAL), ("Impact", 3, AMBER), ("Decay", 12, VIOLET), ("Neutral", 9, MUTED)]
    tot = sum(f for _, f, _ in ph)
    x = 0.6
    for t, f, c in ph:
        w = 12.15 * f / tot
        box(s, x, 2.45, w, 0.8, fill=c, line=None, rounded=False)
        text(s, x + 0.08, 2.55, w - 0.1, 0.6, f"{t}\n{f} f = {1000 * f / 60:.0f} ms", size=11.5, color="0B1220", bold=True)
        x += w
    acard(s, 0.6, 3.65, 4.0, 2.9, "Shape", "One strong impact silhouette\nDirection matches the card's emblem", bs=12.5)
    acard(s, 4.75, 3.65, 4.0, 2.9, "Restraint", "No full-screen white flash\nNever cover the hand or intent", accent=ROSE, bs=12.5)
    acard(s, 8.9, 3.65, 3.85, 2.9, "Boundary", "Presentation only\nResults come from rules_core", accent=AMBER, bs=12.5)

    # ================================================================ 06 / INTEGRATION
    s = D.slide(IN, "Layered master → runtime derivative", "Keep source edits apart from imported game files", notes=(
        "Suggested handoff boundary consistent with the pipeline doc: the KRA/XCF master and the run's provenance stay "
        "outside game/; the reviewed PNG at ship size and its .import sidecar are committed together; the manifest row is "
        "added after generation. Never flatten the only source."), refs=("AP", "T"))
    for j, (t, sub, k, where) in enumerate([("KRA / XCF master", "all layers", "amber", "outside game/"), ("Reviewed PNG", "ship size", "teal", "desk approved/"),
                                            ("game/assets/…png", "+ .import sidecar", "teal", "committed"), ("manifest.json row", "after generation", "violet", "committed"),
                                            ("Scene check", "720p + 1440p", "solid", "owner")]):
        node(s, 0.6 + j * 2.47, 2.4, 2.2, 1.05, t, kind=k, size=13.5, sub=sub)
        text(s, 0.6 + j * 2.47, 3.5, 2.2, 0.3, where, size=11, color=MUTED, align="c")
        if j < 4:
            arr(s, 2.8 + j * 2.47, 2.92, 3.07 + j * 2.47, 2.92, color=MUTED, w=1.5)
    acard(s, 0.6, 4.1, 6.0, 2.45, "Commit together", "PNG + .import sidecar + manifest row\nPrompt file + provenance row (if AI)", bs=12.5)
    acard(s, 6.75, 4.1, 6.0, 2.45, "Never commit", "Unreviewed candidates\nOver-size intermediates\nPrivate references", accent=ROSE, bs=12.5)

    s = D.slide(IN, "Content tiers are packaging metadata", "Defined in docs/DOCUMENTATION_STANDARDS.md; enforced by the validator", notes=(
        "Tier definitions follow docs/DOCUMENTATION_STANDARDS.md as of 2026-11-12: T0 is a tag for assets with no adult content, T1 is suggestive, and T2 is explicit in the Steam/PC base game. Explicit content may affect gameplay. validate_assets.cpp still fails a T2 entry unless depot is 'dlc'; that check was not changed in the docs pass. "
        "This course and every image in it are T0; the decks contain no explicit imagery or generation instructions. All "
        "characters are adults."), refs=("AP",), lab=True)
    for j, (t, d, c, rule) in enumerate([("T0  Clean", "No adult content; store surfaces and marketing", TEAL, "manifest tag only"),
                                         ("T1  Suggestive", "Suggestive poses, flirtation, romance framing", AMBER, "base game"),
                                         ("T2  Explicit", "In the Steam/PC base game (2026-11-12)", ROSE, "validator still wants depot dlc")]):
        acard(s, 0.6 + j * 4.1, 2.35, 3.95, 2.6, t, d + "\n\n→ " + rule, accent=c, bs=12.5)
    acard(s, 0.6, 5.2, 12.15, 1.35, "No silent fallback", "A T2 asset never substitutes for a missing T0/T1 asset; packaging checks run before any "
          "release claim. Adult status is a design property reviewed in every image.", accent=VIOLET, bs=12.5)

    m = asset_manifest()
    s = D.slide(IN, "The build gate: what CI rejects", "Rules read from game/tools/validate_assets.cpp", notes=(
        f"The validator checks every manifest entry ({len(m)} today). Enumerations, provenance fields, blocker logic and the "
        "T2 depot rule are listed as implemented. Runs in local CI (game/tools/ci/local_run.sh) and in the ctest suite "
        "(assets_test.cpp exercises each failure message)."), refs=("AP",), lab=True)
    table(s, 0.6, 2.3, 12.15, [3.6, 8.55], [
        ["Check", "Fails when"],
        ["Enumerations", "kind, status, origin or tier outside the allowed set"],
        ["Notes", "notes missing"],
        ["AI provenance", "ai_* origin without tool, model, model_licence, model_source, seed_or_prompt_ref"],
        ["LoRA provenance", "lora without lora_licence and lora_source"],
        ["Unknown licence", "model_licence or lora_licence 'unknown' without a production_blocker"],
        ["Blocked + ready", "production_ready with a production_blocker"],
        ["T2 placement", "tier T2 without depot = dlc"],
    ], rowh=0.52, size=12.5)

    # ================================================================ 07 / QA
    s = D.slide(QA, "Human + agent asset QA", "Automate objective checks; reserve art acceptance for people", notes=(
        "Suggested QA split. Everything in the agent column is measurable from files (the figures in this deck were computed "
        "that way). A vision model may flag candidate defects, but it cannot certify adult status, consent, or artistic "
        "quality; those stay with the owner."), refs=("MCP",), lab=True)
    for j, (h, c, b) in enumerate([("Agent / script", TEAL, "Dimensions and RGBA mode\nAlpha bounds + feet baseline\nManifest fields + validator\nImport flags, file size\nContact sheets, grayscale"),
                                   ("Owner", AMBER, "Adult read + T0\nIdentity vs character sheet\nSilhouette at frame size\nTone, palette, style\nFinal keep in context"),
                                   ("Never automated", ROSE, "Approving an image\nAdult or consent judgement\nTier changes\nWrites into game/ without review")]):
        acard(s, 0.6 + j * 4.1, 2.3, 3.95, 4.25, h, b, accent=c, bs=13.5)

    s = D.slide(QA, "A pre-commit checklist an agent can run", "Every row is a measurement made in this deck", notes=(
        "Proposed checks, each demonstrated on the shipped files in earlier slides. Implementing them as a script would sit "
        "next to the existing validator; this deck does not add one."), refs=("T",), lab=True)
    table(s, 0.6, 2.3, 12.15, [3.0, 4.6, 4.55], [
        ["Check", "How", "Pass"],
        ["Size + mode", "PIL size / mode", f"{cw}×{ch} RGBA for cards and sprites"],
        ["Sprite baseline", "lowest row with α > 128", "same y for all sprites (or pivot stored)"],
        ["Alpha fringe", "composite on 4 backgrounds", "owner sign-off on contact sheet"],
        ["Grayscale read", "luminance conversion", "functions distinguishable"],
        ["Import flags", ".import [params]", "match the agreed preset"],
        ["Manifest", "rp_validate_assets", "no issues"],
    ], rowh=0.55, size=12.5)

    s = D.slide(QA, "Measure accepted assets per studio hour", "Count integration and QA, not just rendering", notes=(
        "Hypothetical runs for teaching, not measured productivity. A: fast renders, heavy cleanup and two re-imports. B: "
        "slower renders from a guide, light cleanup. Include rejected candidates and integration rework."), lab=True)
    chart(s, XL_CHART_TYPE.BAR_STACKED, 0.6, 2.25, 7.8, 3.3, cats=["B: guide + sheet", "A: prompt only"],
          series=[("Render", (18, 10)), ("Paintover", (16, 32)), ("Import + QA", (8, 18))], colors=[TEAL, AMBER, VIOLET],
          labels=True, lblfmt="0", numfmt="0", gap=50, overlap=100)
    table(s, 8.7, 2.3, 4.05, [1.3, 1.35, 1.4], [["Run", "Accepted", "Per hour"], ["A", "3", ("3.0", ROSE)], ["B", "4", ("5.7", TEAL)]], rowh=0.6, size=14)
    acard(s, 8.7, 4.3, 4.05, 1.25, "Formula", "accepted ÷ all minutes × 60", accent=AMBER, bs=12.5)
    text(s, 0.6, 5.8, 12.1, 0.7, "Hypothetical. A = 60 minutes for 3; B = 42 minutes for 4.", size=12.5, color=MUTED)

    s = D.slide(QA, "Vertical-slice handoff exercise", "Deliver a coherent miniature set, reviewed in the game camera", notes=(
        "Workshop scope suggestion, not a roadmap change. Each item uses the existing workflow family and passes the "
        "checklist above. Include KRA masters, prompt files, provenance rows, manifest entries and a list of unresolved "
        "defects."), refs=("AP",), lab=True)
    for j, (t, wf, rel) in enumerate([("One card illustration", "card_art", "assets/cards/strike.png"),
                                      ("One enemy portrait", "character_card", "assets/characters/e3_twin_blades.png"),
                                      ("One anchored sprite", "enemy_sprite", "assets/enemies/e3_twin_blades_sprite.png"),
                                      ("One background", "background", "assets/backgrounds/fight_arena.png")]):
        x = 0.6 + j * 3.1
        game_pic(s, rel, x, 2.3, 2.85, 2.6, bg="34445F" if "sprite" in rel else None)
        text(s, x, 5.0, 2.85, 0.3, t, size=13, color=TXT, bold=True, align="c")
        text(s, x, 5.32, 2.85, 0.3, f"workflow: {wf}", size=11, color=MUTED, align="c")
    text(s, 0.6, 6.0, 12.1, 0.5, "Current placeholders shown; replace pixels behind the same manifest ids.", size=12, color=AMBER)

    fw, fh = card_frame_min()
    s = D.slide("REFERENCE CARD", "One-page delivery spec", "Values read from the repository; tests to run are labelled", notes=(
        "Consolidated from the slides above. 'Repo' values are read from workflows, prompts, scenes, project.godot and "
        ".import files at build time."), refs=("T", "AP"), lab=True)
    table(s, 0.6, 2.25, 12.15, [2.3, 4.2, 3.3, 2.35], [
        ["Asset", "Repo spec", "Test", "Watch"],
        ["Card art", f"{cw}×{ch} RGBA, frame min {fw}×{fh}", "frame size at 720p / 1440p", "minification"],
        ["Enemy sprite", f"{cw}×{ch} RGBA, alpha", "shared baseline, 4 backgrounds", "feet, halos"],
        ["Character card", f"{cw}×{ch}", "identity vs sheet", "drift"],
        ["Background", "1920×1080", "scene bands overlay", "busy hand band"],
        ["Import", "Lossless, no mipmaps, fix alpha border", "Linear vs Nearest", "fringes"],
        ["Manifest", "kind / status / origin / tier", "rp_validate_assets", "AI provenance"],
        ["Tier", "T0 today", "T2 → depot dlc", "fallbacks"],
    ], rowh=0.52, size=11.5, hsize=11)

    s = D.opening("Six habits for shipping anime assets", "What survives the next art pass", notes="Summary.")
    for j, (h, b, c) in enumerate([("Judge at frame size", "Cards are minified; check them that way", TEAL),
                                   ("One canvas, one baseline", "Sprites share size and feet line", TEAL),
                                   ("Text lives in the UI", "strings.csv keys, never pixels", AMBER),
                                   ("Same id, new pixels", "Stable manifest ids and prompt asset_ids", AMBER),
                                   ("Measure, then decide", "Memory, alpha, filtering from the files", VIOLET),
                                   ("Owner keeps", "Scripts check; people accept", ROSE)]):
        col, row = j % 3, j // 3
        x, y = 0.6 + col * 4.1, 2.35 + row * 2.1
        box(s, x, y, 3.95, 1.85, fill=CARD, line=LINE)
        num(s, x + 0.45, y + 0.5, j + 1, color=c, r=0.27, size=14)
        text(s, x + 0.95, y + 0.3, 2.9, 0.4, h, size=15.5, color=TXT, bold=True)
        text(s, x + 0.95, y + 0.82, 2.85, 0.9, b, size=12.5, color=MUTED)
