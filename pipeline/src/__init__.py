"""Rogue Play asset and ML pipeline (``pipeline/docs/architecture_plan.md``).

``control/`` starts this package as worker jobs and never imports it, so the
torch-heavy modules stay out of the desk process. Everything here is stdlib
plus PyYAML until a job kind pins a heavier dependency.
"""

from pathlib import Path

__version__ = "0.1.0"

PACKAGE_ROOT = Path(__file__).resolve().parent
PIPELINE_ROOT = PACKAGE_ROOT.parents[1]          # pipeline/
CONFIG_DIR = PIPELINE_ROOT / "configs"
REPO_ROOT = PIPELINE_ROOT.parent
MODELS_LOCK = REPO_ROOT / "game" / "tools" / "art" / "comfyui" / "models.lock.json"
PIPELINE_LOCK = CONFIG_DIR / "pipeline.lock.json"
ARTIST_BLOCK = CONFIG_DIR / "artist_block.yaml"
