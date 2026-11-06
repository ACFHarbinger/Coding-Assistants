#!/usr/bin/env python3
"""Rewrite models-ledger.csv from the art model lock. Does not download files."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "game" / "tools" / "art" / "comfyui" / "models.lock.json"
OUT = Path(__file__).resolve().parent / "models-ledger.csv"
FIELDS = (
    "file",
    "folder",
    "lock_key",
    "role",
    "status",
    "licence",
    "commercial_outputs",
    "source",
    "sha256",
    "notes",
)


def rows() -> list[dict[str, str]]:
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    models = lock["models"]
    built = []
    for key in sorted(models):
        meta = models[key]
        folder, _, filename = key.rpartition("/")
        commercial = meta.get("commercial_use")
        built.append(
            {
                "file": filename,
                "folder": folder,
                "lock_key": key,
                "role": folder or "model",
                "status": "pinned",
                "licence": str(meta.get("license") or ""),
                "commercial_outputs": "yes" if commercial is True else "no" if commercial is False else "",
                "source": str(meta.get("source") or ""),
                "sha256": str(meta.get("sha256") or ""),
                "notes": " ".join(str(meta.get("notes") or "").split()),
            }
        )
    return built


def write(path: Path = OUT) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows())


if __name__ == "__main__":
    write()
    print(f"sync_ledger: {len(rows())} rows -> {OUT}")
