"""Check both decks: notes, canvas bounds, links, and picture provenance.

Picture rule (anime only, no realistic images): every embedded picture must be
named by kit.py as
  img:anime:<key>      -> an entry in assets/manifest.json whose file hash matches
  img:game:<path>      -> an existing file under game/
  img:derived:<path>   -> computed from an existing file under game/
Anything else fails, as does a manifest entry whose hash no longer matches.
"""
import hashlib
import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

DECK = Path(__file__).resolve().parents[1]
GAME = DECK.parents[1] / "game"
NAMES = ("Anime_Art_Production", "Anime_Game_Asset_Delivery")

manifest = json.loads((DECK / "assets/manifest.json").read_text())["assets"]
anime = {}
for a in manifest:
    data = (DECK / "assets" / a["file"]).read_bytes()
    assert hashlib.sha256(data).hexdigest() == a["sha256"], ("hash drift", a["file"])
    assert a["style"] in ("anime", "stylized illustration"), ("style", a["file"])
    anime[a["key"]] = hashlib.sha1(data).hexdigest()

failed = False
for name in sys.argv[1:] or NAMES:
    path = DECK / (name + ".pptx")
    if not path.exists():
        print(name, "missing")
        failed = True
        continue
    p = Presentation(path)
    links = pics = 0
    for i, s in enumerate(p.slides, 1):
        assert s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip(), (name, i, "notes")
        for sh in s.shapes:
            assert sh.left >= 0 and sh.top >= 0, (name, i, sh.name, "negative offset")
            assert sh.left + sh.width <= p.slide_width and sh.top + sh.height <= p.slide_height, (name, i, sh.name, "out of canvas")
            if sh.has_text_frame:
                links += sum(bool(r.hyperlink.address) for para in sh.text_frame.paragraphs for r in para.runs)
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                pics += 1
                kind, _, key = sh.name.partition(":")[2].partition(":")
                assert sh.name.startswith("img:"), (name, i, sh.name, "unlabelled picture")
                if kind == "anime":
                    assert anime.get(key) == sh.image.sha1, (name, i, key, "not the allow-listed file")
                elif kind in ("game", "derived"):
                    assert (GAME / key).is_file(), (name, i, key, "no such game file")
                else:
                    raise AssertionError((name, i, sh.name, "unknown picture origin"))
    assert links > 10, (name, "too few links")
    print(f"{name}: {len(p.slides)} slides, {pics} pictures (all allow-listed), {links} links; notes and bounds OK")
sys.exit(1 if failed else 0)
