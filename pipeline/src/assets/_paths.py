"""Shared repo-root and asset-data path helpers for ``pipeline.src.assets`` (S9, #186).

Centralises all repo-relative directory lookups so asset tools do not rely on
brittle ``Path(__file__).resolve().parents[N]`` chains across subpackages.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT: Path = Path(__file__).resolve().parents[3]
GAME_DIR: Path = REPO_ROOT / "game"
MANIFEST_PATH: Path = GAME_DIR / "data" / "assets" / "manifest.json"
REGISTER_PATH: Path = GAME_DIR / "art" / "ai-register.csv"
CONCEPTS_DIR: Path = GAME_DIR / "art" / "concepts"
ART_UI_DIR: Path = GAME_DIR / "art" / "ui"
RENDERS_ROOT: Path = REPO_ROOT / "temp" / "renders"
CLIPS_ROOT: Path = RENDERS_ROOT / "clips"
RIGS_ROOT: Path = RENDERS_ROOT / "rigs"
# ComfyUI workflows, prompts, character/clip sheets, rigs, lockfiles, provenance (S10d, #191).
COMFY_DATA_DIR: Path = REPO_ROOT / "pipeline" / "data" / "comfyui"
PROVENANCE_PATH: Path = COMFY_DATA_DIR / "provenance.jsonl"
