"""Slide frame, sources and repository-data helpers shared by both Rogue Play decks.

Every picture placed through `pic`, `game_pic` or `derived_pic` is named
`img:<origin>:<key>` so validate.py can prove it came from the anime allow-list
(assets/manifest.json) or from the repository's own game/assets tree.
"""
import io
import json
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

import lib
from lib import AMBER, CARD, LINE, MUTED, TEAL, TXT, _run, box, rgb, text

HERE = Path(__file__).resolve().parent
DECK = HERE.parent
REPO = DECK.parents[1]
ASSETS = DECK / "assets"
GAME = REPO / "game"
DATE = "06 NOV 2026"

REFS = {
    "I": ("Illustrious XL v2.0 model card", "https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0"),
    "A": ("Animagine XL 4.0 model card", "https://huggingface.co/cagliostrolab/animagine-xl-4.0"),
    "SP": ("SDXL paper (Podell et al. 2023)", "https://arxiv.org/abs/2307.01952"),
    "V": ("SDXL VAE fp16 fix", "https://huggingface.co/madebyollin/sdxl-vae-fp16-fix"),
    "C": ("ComfyUI KSampler", "https://docs.comfy.org/built-in-nodes/sampling/ksampler"),
    "R": ("ComfyUI server routes", "https://docs.comfy.org/development/comfyui-server/comms_routes"),
    "CFG": ("Classifier-free guidance (Ho & Salimans 2022)", "https://arxiv.org/abs/2207.12598"),
    "SE": ("SDEdit (Meng et al. 2021)", "https://arxiv.org/abs/2108.01073"),
    "CN": ("ControlNet (Zhang et al. 2023)", "https://arxiv.org/abs/2302.05543"),
    "IP": ("IP-Adapter (Ye et al. 2023)", "https://arxiv.org/abs/2308.06721"),
    "L": ("LoRA (Hu et al. 2021)", "https://arxiv.org/abs/2106.09685"),
    "ES": ("Real-ESRGAN (Wang et al. 2021)", "https://arxiv.org/abs/2107.10833"),
    "BR": ("BiRefNet (Zheng et al. 2024)", "https://arxiv.org/abs/2401.03407"),
    "KS": ("kohya-ss sd-scripts", "https://github.com/kohya-ss/sd-scripts"),
    "K": ("Krita AI Diffusion", "https://github.com/Acly/krita-ai-diffusion"),
    "D": ("Krita control layers", "https://github.com/Acly/krita-ai-diffusion/blob/main/docs/src/content/docs/control-layers.mdx"),
    "KA": ("Krita animation export", "https://docs.krita.org/en/reference_manual/render_animation.html"),
    "MCP": ("Model Context Protocol specification", "https://modelcontextprotocol.io/specification"),
    "M": ("Krita MCP bridge", "https://github.com/thuanlm215/krita-mcp"),
    "G": ("GIMP MCP bridge", "https://github.com/tifyr/gimp3-mcp"),
    "T": ("Godot: importing images", "https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html"),
    "S": ("Godot: 2D sprite animation", "https://docs.godotengine.org/en/stable/tutorials/2d/2d_sprite_animation.html"),
    "CI": ("Godot: CanvasItem texture filter", "https://docs.godotengine.org/en/stable/classes/class_canvasitem.html"),
    "AP": ("Rogue Play art pipeline v0", "docs/design/art_pipeline_v0.md"),
}


def ref_url(k):
    url = REFS[k][1]
    return url if url.startswith("http") else "https://github.com/ACFHarbinger/Project-Rogue-Play/blob/main/" + url


# ---------------------------------------------------------------------- repository data
def workflow(name):
    return json.loads((ROOT / "pipeline/data/comfyui/workflows" / f"{name}.json").read_text())


def model_lock():
    return json.loads((ROOT / "pipeline/data/comfyui/models.lock.json").read_text())


def style():
    return json.loads((ROOT / "pipeline/data/comfyui/prompts/_style.json").read_text())


def asset_manifest():
    return json.loads((GAME / "data/assets/manifest.json").read_text())["assets"]


def import_params(rel):
    """[params] of a Godot .import sidecar as a dict of strings."""
    out, on = {}, False
    for line in (GAME / (rel + ".import")).read_text().splitlines():
        if line.startswith("["):
            on = line.strip() == "[params]"
        elif on and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


# ---------------------------------------------------------------------- deck
class Deck:
    def __init__(self, title, kicker, sections):
        self.title, self.kicker, self.sections = title, kicker, sections
        self.prs = Presentation()
        self.prs.slide_width = Inches(13.333)
        self.prs.slide_height = Inches(7.5)
        self.items = []
        self.agenda = []

    def slide(self, section, title, sub, notes, refs=(), lab=False):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = rgb(lib.BG)
        accent = AMBER if lab else TEAL
        box(s, 0.58, 0.53, 0.45, 0.06, fill=accent, line=None, rounded=False)
        text(s, 1.2, 0.42, 10.0, 0.35, section + ("   •   VISUAL LAB" if lab else ""), size=12, color=accent, bold=True)
        text(s, 0.58, 0.98, 12.15, 0.72, title, size=29, color=TXT, bold=True, name="Title")
        text(s, 0.6, 1.73, 12.1, 0.35, sub, size=14, color=MUTED)
        box(s, 0.55, 7.01, 12.22, 0.01, fill=LINE, line=None, rounded=False)
        sh = text(s, 0.58, 7.12, 10.1, 0.22, "", size=9, color=MUTED)
        p = sh.text_frame.paragraphs[0]
        p.runs[0].text = f"{self.kicker}  •  {DATE}  •  T0  •  anime only" + ("  •  " if refs else "")
        for i, k in enumerate(refs):
            if i:
                _run(p, "  ·  ", 9, MUTED)
            _run(p, REFS[k][0], 9, TEAL).hyperlink.address = ref_url(k)
        text(s, 10.8, 7.1, 2.0, 0.25, "00 / 00", size=10, color=MUTED, align="r", name="SlideNum")
        src = "\n".join(f"{REFS[k][0]}: {ref_url(k)}" for k in refs)
        s.notes_slide.notes_text_frame.text = notes + ("\n\nSources:\n" + src if src else "")
        self.items.append(dict(slide=s, section=section, title=title))
        return s

    def opening(self, title, sub, notes, refs=()):
        return self.slide(self.kicker.upper(), title, sub, notes, refs)

    def agenda_slide(self, title, sub, notes):
        s = self.slide(self.kicker.upper(), title, sub, notes)
        n = len(self.sections)
        half = (n + 1) // 2
        for i, (sec, desc) in enumerate(self.sections):
            col, row = i // half, i % half
            x, y = 0.6 + col * 6.15, 2.3 + row * (4.3 / half)
            h = 4.3 / half - 0.12
            box(s, x, y, 5.95, h, fill=CARD, line=LINE)
            num(s, x + 0.4, y + h / 2, f"{i + 1:02d}", color=TEAL if col == 0 else AMBER, r=0.25, size=11)
            text(s, x + 0.8, y + h / 2 - 0.33, 3.9, 0.3, sec.split(" / ")[1], size=14, color=TXT, bold=True)
            text(s, x + 0.8, y + h / 2 - 0.01, 3.9, 0.3, desc, size=11.5, color=MUTED)
            self.agenda.append((sec, text(s, x + 4.65, y + h / 2 - 0.15, 1.15, 0.3, "", size=11, color=TEAL, align="r")))
        return s

    def sources(self):
        used = []
        for k in REFS:
            used.append(k)
        per = 12
        pages = (len(used) + per - 1) // per
        for p0 in range(0, len(used), per):
            s = self.slide("SOURCES", f"Primary sources {p0 // per + 1} / {pages}",
                           "Clickable titles • documentation, papers and repository files cited on the slides", notes=(
                               "Sources checked 6 November 2026. Documentation does not establish local compatibility or "
                               "benchmark results. Community bridges were read, not installed. Repository paths resolve "
                               "against the project's GitHub tree."))
            for j, k in enumerate(used[p0:p0 + per]):
                col, row = j // 6, j % 6
                x, y = 0.6 + col * 6.15, 2.3 + row * 0.72
                box(s, x, y, 5.95, 0.62, fill=CARD, line=LINE)
                sh = text(s, x + 0.18, y + 0.06, 5.6, 0.3, "", size=12.5, color=TEAL, bold=True)
                r = sh.text_frame.paragraphs[0].runs[0]
                r.text = REFS[k][0]
                r.hyperlink.address = ref_url(k)
                text(s, x + 0.18, y + 0.34, 5.6, 0.25, ref_url(k).replace("https://", ""), size=9.5, color=MUTED)

    def finish(self, out):
        rng = {}
        for i, it in enumerate(self.items, 1):
            lo, hi = rng.get(it["section"], (i, i))
            rng[it["section"]] = (min(lo, i), max(hi, i))
        for sec, shape in self.agenda:
            lo, hi = rng.get(sec, (0, 0))
            shape.text_frame.paragraphs[0].runs[0].text = f"slides {lo}–{hi}" if lo else ""
        total = len(self.items)
        for i, it in enumerate(self.items, 1):
            for sh in it["slide"].shapes:
                if sh.name == "SlideNum":
                    sh.text_frame.paragraphs[0].runs[0].text = f"{i:02d} / {total}"
        self.prs.core_properties.title = self.title
        self.prs.core_properties.subject = "Rogue Play anime-only art production and game-asset delivery (T0)"
        theme_links(self.prs)
        self.prs.save(out)
        return total


def theme_links(prs, color=TEAL):
    from lxml import etree
    ns = "http://schemas.openxmlformats.org/drawingml/2006/main"
    for rel in prs.slide_masters[0].part.rels.values():
        if rel.reltype.endswith("/theme"):
            part = rel.target_part
            root = etree.fromstring(part.blob)
            for tag in ("hlink", "folHlink"):
                for el in root.iter("{%s}%s" % (ns, tag)):
                    for worker in list(el):
                        el.remove(worker)
                    etree.SubElement(el, "{%s}srgbClr" % ns, val=color)
            part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


# ---------------------------------------------------------------------- pictures
def _place(s, src, iw, ih, x, y, w, h, name, label, border, bg=None):
    sc = min(w / iw, h / ih)
    pw, ph = iw * sc, ih * sc
    px, py = x + (w - pw) / 2, y + (h - ph) / 2
    if bg:
        box(s, px, py, pw, ph, fill=bg, line=None, rounded=False)
    pc = s.shapes.add_picture(src, Inches(px), Inches(py), Inches(pw), Inches(ph))
    pc.name = name
    if border:
        box(s, px, py, pw, ph, fill=None, line=LINE, lw=0.75, rounded=False)
    if label:
        text(s, px - 0.3, py + ph + 0.05, pw + 0.6, 0.25, label, size=10, color=MUTED, align="c")
    return px, py, pw, ph


def pic(s, key, x, y, w, h, label=None, border=True):
    """An allow-listed anime illustration from assets/manifest.json."""
    entry = next(a for a in json.loads((ASSETS / "manifest.json").read_text())["assets"] if a["key"] == key)
    p = ASSETS / entry["file"]
    iw, ih = Image.open(p).size
    return _place(s, str(p), iw, ih, x, y, w, h, f"img:anime:{key}", label, border)


def game_pic(s, rel, x, y, w, h, label=None, border=True, bg=None):
    """A file from the repository's game/ tree, placed unchanged."""
    p = GAME / rel
    iw, ih = Image.open(p).size
    return _place(s, str(p), iw, ih, x, y, w, h, f"img:game:{rel}", label, border, bg)


def derived_pic(s, rel, im, x, y, w, h, label=None, border=True):
    """A PIL image computed from a game/ file (grayscale, thumbnail, composite...)."""
    buf = io.BytesIO()
    im.save(buf, "PNG")
    buf.seek(0)
    return _place(s, buf, im.size[0], im.size[1], x, y, w, h, f"img:derived:{rel}", label, border)


def game_image(rel):
    return Image.open(GAME / rel)


# ---------------------------------------------------------------------- small helpers
def acard(s, x, y, w, h, head, body, accent=TEAL, hs=11.5, bs=13):
    box(s, x, y, w, h, fill=CARD, line=LINE)
    box(s, x, y + 0.12, 0.06, h - 0.24, fill=accent, line=None, rounded=False)
    text(s, x + 0.22, y + 0.14, w - 0.36, 0.3, head.upper(), size=hs, color=accent, bold=True)
    text(s, x + 0.22, y + 0.48, w - 0.4, h - 0.56, body, size=bs, color=TXT, spacing=3)


def chip(s, x, y, w, t, fill=CARD, line=TEAL, color=TXT, size=11, h=0.34, bold=True):
    sh = box(s, x, y, w, h, fill=fill, line=line, lw=1.0)
    tf = sh.text_frame
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    _run(p, t, size, color, bold)
    return sh


def num(s, cx, cy, n, color=TEAL, r=0.2, size=12):
    return lib.circle(s, cx, cy, r, fill=color, t=str(n), size=size)


def mono(s, x, y, w, h, lines, size=12, color="CFE3F0"):
    sh = text(s, x, y, w, h, lines, size=size, color=color, spacing=2)
    for p in sh.text_frame.paragraphs:
        for r in p.runs:
            r.font.name = "DejaVu Sans Mono"
    return sh


def note(s, t, y=6.55, color=MUTED, size=11):
    text(s, 0.6, y, 12.1, 0.4, t, size=size, color=color, italic=True)


def steps_list(s, x, y, w, items, gap=0.62, size=14):
    """Numbered list: items are (label, colour[, detail])."""
    for j, it in enumerate(items):
        t, c = it[0], it[1]
        yy = y + j * gap
        num(s, x + 0.22, yy + 0.25, j + 1, color=c, r=0.21, size=12)
        lw = (w * 0.4) if len(it) > 2 else (w - 0.6)
        text(s, x + 0.6, yy + 0.07, lw, 0.4, t, size=size, color=TXT, bold=True)
        if len(it) > 2:
            text(s, x + 0.7 + lw, yy + 0.1, w - lw - 0.7, 0.4, it[2], size=12.5, color=MUTED)
