"""Build the anime-only Rogue Play decks into docs/deck/.

Usage: python build.py [Anime_Art_Production|Anime_Game_Asset_Delivery ...]

Figures read repository data at build time; pictures come only from the
allow-listed anime set (assets/manifest.json) or from game/assets.
"""
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from kit import Deck  # noqa: E402

DECKS = {
    "Anime_Art_Production": ("Anime Art Production", "Anime art production", ["art_a", "art_b"]),
    "Anime_Game_Asset_Delivery": ("Anime Game Asset Delivery", "Game asset delivery", ["game_a", "game_b"]),
}

for name in sys.argv[1:] or DECKS:
    title, kicker, mods = DECKS[name]
    loaded = []
    for m in mods:
        try:
            loaded.append(importlib.import_module(m))
        except ModuleNotFoundError as e:
            if e.name != m:
                raise
    if not loaded:
        print(name, "skipped (no slide modules yet)")
        continue
    D = Deck(title, kicker, loaded[0].SECTIONS)
    for mod in loaded:
        mod.build(D)
    D.sources()
    total = D.finish(HERE.parent / f"{name}.pptx")
    print(f"{name}: {total} slides")
