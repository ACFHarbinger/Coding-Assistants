"""Read the local llama.cpp preset file. This module never starts a model."""

from __future__ import annotations

from pathlib import Path

from src.artlab.jobs import repo_root

# Roles are dashboard copy. They describe how the overseer may run a preset.
# The dashboard does not call these models to approve an image.
ROLES = {
    "qwen3.8-27b-q6-agent": (
        "Gatekeeper and main actor on both GPUs. Keep it down while ComfyUI is running."
    ),
    "qwen3.5-9b-service": (
        "Cheap art-caption assistant on the card ComfyUI is not using. Text only."
    ),
    "qwen3.6-35b-a3b-fast": (
        "Fast low-stakes drafting on one almost empty card. It does not fit beside ComfyUI."
    ),
    "qwen3.5-122b-a10b-big": (
        "Four-card preset. Untested here, and it cannot load on the two-GPU rig."
    ),
}


def presets_path() -> Path:
    return repo_root() / "pipeline" / "data" / "generation" / "llm" / "presets.ini"


def parse_presets(text: str) -> list[dict[str, object]]:
    """Parse a llama.cpp ``--models-preset`` file into sections."""
    sections: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    names: set[str] = set()
    for line_number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith(";") or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            name = line[1:-1].strip()
            if not name or name in names:
                raise ValueError(f"presets.ini:{line_number}: bad section {name!r}")
            names.add(name)
            current = {"name": name, "values": {}}
            sections.append(current)
            continue
        if current is None and line.startswith("version") and "=" in line:
            continue
        if "=" not in line or current is None:
            raise ValueError(f"presets.ini:{line_number}: expected key = value inside a section")
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            raise ValueError(f"presets.ini:{line_number}: empty key")
        current["values"][key] = value.strip()  # type: ignore[index]
    return sections


def _present(path_text: str) -> bool:
    if not path_text:
        return False
    return Path(path_text).expanduser().is_file()


def describe_presets(path: Path | None = None) -> list[dict[str, object]]:
    """Return preset name, role, and whether the local files are on disk."""
    source = path or presets_path()
    text = source.read_text(encoding="utf-8") if source.is_file() else ""
    described = []
    for section in parse_presets(text):
        values = section["values"]
        assert isinstance(values, dict)
        model = str(values.get("model", ""))
        mmproj = str(values.get("mmproj", ""))
        model_present = _present(model)
        mmproj_present = True if not mmproj else _present(mmproj)
        described.append(
            {
                "name": section["name"],
                "role": ROLES.get(str(section["name"]), "Local preset."),
                "model": model,
                "mmproj": mmproj,
                "model_present": model_present,
                "mmproj_present": mmproj_present,
                "files_present": model_present and mmproj_present,
                "ctx_size": str(values.get("ctx-size", "")),
                "tensor_split": str(values.get("tensor-split", "")),
            }
        )
    return described
