#!/usr/bin/env python3
"""Dataset gate for LoRA training (RP-12E, issue #65).

Runs before any training starts and refuses a dataset that would put the
project on the wrong side of its own art policy (ROADMAP section 7, owner
decision 2026-10-14):

- every image has a caption .txt next to it (kohya caption_extension);
- every caption tag is screened against lora_policy.deny_tags in
  game/tools/art/comfyui/models.lock.json — the single source of truth, the
  same list run_batch.py screens trained-LoRA tags against, with the same
  normalization (strip, lowercase, underscores to spaces) and the exact
  whole-token rule of pipeline/docs/architecture_plan.md §10.2;
- every image has a row in dataset_manifest.json recording source, licence,
  adult-only confirmation and author.

Any violation, printed to stdout, exits 1. A clean dataset exits 0 with a
one-line summary. Standard library only.
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_LOCK = HERE.parent / "comfyui" / "models.lock.json"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
REQUIRED_ROW_FIELDS = ("file", "source", "licence", "adult_only", "author")


def normalize_tag(tag):
    """Same normalization run_batch.lora_training_tags applies."""
    return tag.strip().lower().replace("_", " ")


def caption_tags(text):
    """Tags of a kohya caption file: comma- or newline-separated."""
    for chunk in text.replace("\n", ",").split(","):
        tag = normalize_tag(chunk)
        if tag:
            yield tag


def denied_terms(tag, deny):
    """Deny-list terms that equal this caption token exactly.

    Architecture plan §10.2 (owner decision 2026-11-14): a caption is split on
    commas and each token is matched by exact equality after normalization.
    Prose is never word-scanned, so `a young woman` or `lolita fashion` cannot
    hit; the token `loli` does. Predicted WD tags carry the prose cases.
    """
    return {term for term in deny if tag == term}


def load_deny_tags(lock_path):
    lock = json.loads(Path(lock_path).read_text(encoding="utf-8"))
    policy = lock.get("lora_policy")
    if not isinstance(policy, dict) or not policy.get("deny_tags"):
        raise ValueError(f"{lock_path}: lora_policy.deny_tags missing or empty")
    return {normalize_tag(tag) for tag in policy["deny_tags"]}


def check_dataset(dataset_dir, manifest_path, lock_path):
    """Returns a list of violation strings (empty when the dataset is clean)."""
    dataset_dir = Path(dataset_dir)
    errors = []
    if not dataset_dir.is_dir():
        return [f"dataset directory not found: {dataset_dir}"]
    deny = load_deny_tags(lock_path)

    images = sorted(
        path for path in dataset_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )
    if not images:
        errors.append(f"no images ({'|'.join(sorted(IMAGE_SUFFIXES))}) under {dataset_dir}")

    rows = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        return [f"{manifest_path}: manifest must be a JSON array of image rows"]
    by_file = {}
    for row in rows:
        if not isinstance(row, dict) or "file" not in row:
            errors.append(f"{manifest_path}: every row needs a \"file\" key")
            continue
        name = str(row["file"])
        if name in by_file:
            errors.append(f"{manifest_path}: duplicate row for {name}")
        by_file[name] = row

    screened = 0
    claimed = set()
    for image in images:
        rel = image.relative_to(dataset_dir).as_posix()
        row = by_file.get(rel)
        if row is None:
            row = by_file.get(image.name)
            key = image.name
        else:
            key = rel
        if row is not None:
            claimed.add(key)
        if row is None:
            errors.append(f"{rel}: no licence row in {manifest_path}")
        else:
            for field in REQUIRED_ROW_FIELDS:
                if field not in row or row[field] in (None, ""):
                    errors.append(f'{rel}: manifest row lacks "{field}"')
            if row.get("adult_only") is not True:
                errors.append(f'{rel}: manifest row must confirm adult_only: true')

        caption = image.with_suffix(".txt")
        if not caption.is_file():
            errors.append(f"{rel}: missing caption {caption.name}")
            continue
        screened += 1
        try:
            text = caption.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"{rel}: caption is not UTF-8 text")
            continue
        hits = sorted({term for tag in caption_tags(text) for term in denied_terms(tag, deny)})
        if hits:
            errors.append(
                f"{rel}: caption tags {', '.join(hits)} are on lora_policy.deny_tags; "
                "remove or re-caption the image"
            )

    for name in sorted(by_file):
        if not (dataset_dir / name).is_file() and not any(p.name == name for p in images):
            errors.append(f"{manifest_path}: row for {name} has no image in the dataset")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", required=True, help="dataset image directory")
    parser.add_argument("--manifest", required=True, help="dataset_manifest.json path")
    parser.add_argument("--lock", default=str(DEFAULT_LOCK),
                        help="models.lock.json path (default: the ComfyUI lock beside this tool)")
    args = parser.parse_args(argv)
    try:
        errors = check_dataset(args.dataset, args.manifest, args.lock)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"check_dataset: {exc}")
        return 1
    if errors:
        for error in errors:
            print(f"check_dataset: {error}")
        print(f"check_dataset: FAIL ({len(errors)} problem(s)); training must not start")
        return 1
    print("check_dataset: PASS (images, captions and licence rows screened)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
