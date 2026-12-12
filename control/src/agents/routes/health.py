"""``GET /health``: answered by the server itself (``ControlHandler._health``), before authentication."""

from __future__ import annotations

from src.agents.routes import OPEN, Route

ROUTES: tuple[Route, ...] = (
    Route("GET", "/health", OPEN, "_health"),
)
