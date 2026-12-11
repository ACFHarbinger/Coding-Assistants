"""Front page counts for the dashboard. This does not probe ComfyUI."""

from __future__ import annotations

from src.artlab.jobs import list_jobs, workflow_names
from src.dashboard.review.catalog import catalog
from src.dashboard.review.drafts import list_drafts
from src.dashboard.overseer.ledger import ledger_rows
from src.dashboard.review.sets import list_sets
from src.dashboard.scope import models_root


def overview() -> dict:
    jobs = list_jobs()
    counts = {"pending": 0, "ready_for_batch": 0, "kept": 0, "rejected": 0}
    for job in jobs:
        status = job.get("status")
        if status in counts:
            counts[status] += 1
    board = catalog()
    rows = ledger_rows()["rows"]
    present = sum(1 for row in rows if row["present"])
    prompt_issues = sum(len(item["issues"]) for item in board["prompts"])
    workflow_issues = sum(len(item["issues"]) for item in board["workflows"])
    return {
        "jobs": counts,
        "sets": len(list_sets()),
        "drafts": len(list_drafts()),
        "prompts": len(board["prompts"]),
        "workflows": workflow_names(),
        "models_root": str(models_root()),
        "pipeline": [
            {"id": "style", "label": "Style block", "state": "ready", "detail": "T0 prefix and negative block"},
            {
                "id": "workflows",
                "label": "Workflows",
                "state": "ready" if workflow_issues == 0 else "attention",
                "detail": f"{len(board['workflows'])} files",
            },
            {
                "id": "prompts",
                "label": "Prompt files",
                "state": "ready" if prompt_issues == 0 else "attention",
                "detail": f"{len(board['prompts'])} prompts, {prompt_issues} issues",
            },
            {
                "id": "models",
                "label": "Model lock",
                "state": "ready" if present == len(rows) and rows else "partial",
                "detail": f"{present} of {len(rows)} files on disk",
            },
            {"id": "review", "label": "Human review", "state": "ready", "detail": f"{counts['kept']} kept, {counts['rejected']} rejected"},
        ],
    }
