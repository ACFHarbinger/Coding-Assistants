# Anime game-asset slide decks

Two companion courses for Project Rogue Play: anime art production and game-asset delivery. All example graphics are original stylized vector diagrams, not photographs or model benchmarks. The repository's Illustrious XL v2.0 choice is retained. Recommendations do not change runtime assets, game mechanics or the art bible.

## Rebuild

```bash
uv sync --project docs/deck
uv run --project docs/deck python docs/deck/scripts/build.py
uv run --project docs/deck python docs/deck/scripts/validate.py
python3 docs/deck/scripts/export_pdf.py
```

`uv sync` creates `docs/deck/.venv` (ignored) using `uv.lock`. PDF export requires LibreOffice. Scripts resolve paths relative to themselves and work from any current directory. No models, ComfyUI server, editor bridge or GPU are needed.

## Outputs

- [Anime art production](Anime_Art_Production.pptx) / [PDF](Anime_Art_Production.pdf)
- [Game asset delivery](Anime_Game_Asset_Delivery.pptx) / [PDF](Anime_Game_Asset_Delivery.pdf)
- Each deck has matching Markdown notes, source links and editable diagrams.

## Evidence

Local scope: [art pipeline](../design/art_pipeline_v0.md), [project roadmap](../moon/ROADMAP.md), and the workflows under `game/tools/art/comfyui`. External primary documentation is linked on slides and in notes. Proposed sizes and experiment ranges are labelled; shipped card size is read from the existing card workflow. No model inference or MCP bridge was exercised. Illustrative assets are teaching diagrams, not approved production art. Content is T0 and anime-only; optional content-tier handling is discussed without explicit imagery.

## Validation

Both PPTX files reopen successfully: 21 and 22 slides, with 25 and 14 clickable links respectively. Every slide has notes and every shape is inside the canvas. Both PDF exports succeeded; the sprite-anchor page was visually inspected. The local venv uses Python 3.12.16. GPU inference, editor bridges and engine import were not run. This is documentation validation, not a production asset benchmark.
