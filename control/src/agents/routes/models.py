"""The model list, ``/ca/models`` (plan §5 row "models", 1 command).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``get_available_models`` | ``GET /ca/models`` | ANY |

The answer is ``{provider: [model, ...]}``, as Tauri's ``HashMap<String, Vec<String>>``. It
runs ``opencode models``, ``ollama list`` and ``vibe --help`` with fixed arguments (nothing
from the caller), so it stays ANY as the lane brief says. ``RUN`` and ``SECRET`` are the
outside reads; tests replace them (``workspace/models.py``).
"""

from __future__ import annotations

from src.agents.routes import ANY, Route
from src.agents.workspace import models
from src.shared.request import Request

RUN: models.Run = models.run_cli
SECRET: models.Secret | None = None  # None: the environment half of hub::secret::resolve


def get_available_models(_request: Request) -> dict[str, list[str]]:
    return models.available_models(RUN, SECRET)


ROUTES = (Route("GET", "/ca/models", ANY, get_available_models),)
