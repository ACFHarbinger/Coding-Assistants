"""Read-only view of workflows, prompts, style, and custom-node pins."""

from __future__ import annotations

import json
from pathlib import Path

from src.artlab.jobs import repo_root

_FORMAT = "rp-comfy-segments@1"


def _art() -> Path:
    return repo_root() / "game" / "tools" / "art" / "comfyui"


def _read(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def catalog() -> dict:
    art = _art()
    workflows = []
    known = set()
    for path in sorted((art / "workflows").glob("*.json")):
        data = _read(path)
        pipeline = data.get("pipeline") if isinstance(data.get("pipeline"), list) else []
        issues = []
        if data.get("format") != _FORMAT:
            issues.append(f"format is {data.get('format')!r}, expected {_FORMAT}")
        if not pipeline:
            issues.append("pipeline is empty")
        known.add(path.stem)
        workflows.append(
            {
                "name": path.stem,
                "format": data.get("format") or "",
                "asset_type": data.get("asset_type") or "",
                "pipeline": [str(item) for item in pipeline],
                "stage_defaults": data.get("stage_defaults") if isinstance(data.get("stage_defaults"), dict) else {},
                "issues": issues,
            }
        )
    prompts = []
    for path in sorted((art / "prompts").glob("*.json")):
        if path.name.startswith("_"):
            continue
        data = _read(path)
        issues = []
        workflow = str(data.get("workflow") or "")
        if workflow not in known:
            issues.append("workflow is not a pinned workflow file")
        if not str(data.get("positive") or "").strip():
            issues.append("positive prompt is empty")
        if not isinstance(data.get("seed"), int):
            issues.append("seed is missing")
        prompts.append(
            {
                "asset_id": str(data.get("asset_id") or path.stem),
                "workflow": workflow,
                "seed": data.get("seed"),
                "target": str(data.get("target") or ""),
                "positive": str(data.get("positive") or ""),
                "issues": issues,
            }
        )
    style = _read(art / "prompts" / "_style.json")
    lora = style.get("lora") if isinstance(style.get("lora"), dict) else {}
    nodes = []
    lock = _read(art / "custom_nodes.lock.json")
    for node in lock.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        nodes.append(
            {
                "id": str(node.get("id") or ""),
                "repo": str(node.get("repo") or ""),
                "commit": str(node.get("commit") or ""),
                "license": str(node.get("license") or ""),
            }
        )
    return {
        "workflows": workflows,
        "prompts": prompts,
        "style": {
            "positive_prefix": str(style.get("positive_prefix") or ""),
            "negative_block": str(style.get("negative_block") or ""),
            "lora_name": str(lora.get("name") or ""),
        },
        "nodes": nodes,
    }
