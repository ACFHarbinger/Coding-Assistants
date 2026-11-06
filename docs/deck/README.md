# Anime game-asset slide decks

Two anime-only courses for Project Rogue Play, built on a shared kit ported from the Project Dark Star decks:

- [Anime art production](Anime_Art_Production.pptx): 56 slides. Direction, model, pipeline, control, repair, studio, LoRA, agents, review.
- [Game asset delivery](Anime_Game_Asset_Delivery.pptx): 37 slides. Contract, cards, sprites, textures, scenes, integration, QA.

Content is T0 and every character is an adult. There are no realistic or photographic images.

## Rebuild

```bash
uv sync --project docs/deck
uv run --project docs/deck python docs/deck/scripts/build.py      # both decks, or name one
uv run --project docs/deck python docs/deck/scripts/validate.py
python3 docs/deck/scripts/export_pdf.py                           # optional, needs LibreOffice; PDFs are not committed
```

`uv sync` creates the ignored `docs/deck/.venv` from `uv.lock` (python-pptx, Pillow, lxml). No model, ComfyUI server, GPU or editor bridge is needed. See the [Development Guide](../DEVELOPMENT.md#anime-slide-deck-tooling-docsdeck) for environment setup and commands.

## Layout

| File | Role |
| --- | --- |
| `scripts/lib.py` | Drawing primitives: cards, typed nodes, native tables and charts (Rogue Play palette) |
| `scripts/kit.py` | Slide frame, agenda, sources, repository-data readers, provenance-named pictures |
| `scripts/art_a.py`, `art_b.py` | Art production deck |
| `scripts/game_a.py`, `game_b.py` | Game asset delivery deck |
| `scripts/build.py` | Builds the decks, fills agenda ranges and slide numbers |
| `scripts/validate.py` | Notes, canvas bounds, links and picture provenance |
| `assets/` | Allow-listed anime teaching images with a hashed `manifest.json` |

## Evidence

Figures are read from the repository at build time: workflows, prompt files, `models.lock.json`, `train_lora.sh`, `game/data/assets/manifest.json`, `.import` sidecars, `project.godot`, `card_frame.tscn`, `grey_box_fight.tscn` and the shipped PNGs. Rebuilding after those change updates the slides.

Computed charts state their formula on the slide and in the notes. Values labelled "try" are experiment ranges, not production settings. Accepted-per-hour examples are labelled hypothetical.

The decks flag owner questions without changing anything:
- the ×4 upscale stage for 360 × 576 cards
- Nearest filtering with no mipmaps for minified anime cards
- the sprites' 17 px baseline spread and full-canvas soft alpha

## Pictures

`validate.py` fails on any picture that is not one of these:
- an `assets/manifest.json` entry whose SHA-256 matches
- a file under `game/`
- an image computed from a file under `game/`, such as a grayscale or composite

The nine anime images are AI-generated teaching illustrations from the Dark Star computer-vision deck. They are not Rogue Play characters and not approved art. Game images are the shipped T0 placeholders.

## Not done

No GPU inference, model download, MCP bridge or engine import was run. No game asset, prompt, workflow, model lock or roadmap item was changed.
