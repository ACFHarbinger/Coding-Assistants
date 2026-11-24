# Charlotte A/B dataset prep (issue #146, CPU dry run — 2026-11-24)

**Author:** Kimi (Fernandes's) · **Prep tool:** `game/tools/art/lora_training/charlotte_ab.py`
**Source:** the owner's Character-1 manifest at
`/run/media/pkhunter/3d451180-2fa3-4340-a650-d16d05c4b491/Rogue-Play-Datasets/Character-1/manifest.csv`
(256 rows; the source drive must be mounted at train time — images are referenced, not copied).

## The owner experiment (from the dataset TODO.md)

Does more data beat a smaller but more solid dataset? Two runs, identical
settings, differing only in the training rows:

| Arm | Rows | Composition |
| --- | --- | --- |
| **A (full)** | 223 training + 33 held-out | every manifest row, incl. `owner_rejected_as_unusable` (12) and unrecorded tier |
| **B (curated)** | 215 training + 29 held-out | arm A minus the 12 `owner_rejected_as_unusable` rows |

## Held-out protocol (reserved by source BEFORE training)

Held-out examples are reserved **by source** (`series`): one row per series
with ≥ 2 members, chosen deterministically (highest sha256), identical
reservation in both arms. Held-out rows never enter training; they feed the
7-probe evaluation grid. Evaluate both arms on the **29 shared held-out
files** (4 of arm A's 33 held-out files are rejected rows arm B excludes —
use the intersection for the A/B comparison).

## Output layout (written by the prep tool)

- `arm_a/`, `arm_b/` each: `training_rows.json`, `held_out.json`,
  `captions/<stem>.txt` (starter kohya captions, trigger first:
  `charlotte_rp, 1girl, <kind>[, <short description>]`), `dry_run_report.json`.
- Dry run result 2026-11-24: **PASS** — every referenced PNG exists and
  probes as a readable image (all 864×1152, 3:4 — `enable_bucket=true` in
  `train_lora.sh` matters here).

## Training runbook (CPU dry run only so far)

GPU training starts only after the owner's go + Claude's GPU lock, and is
labelled **mechanics-only, not a keeper adapter** (5-still pose-lock risk is
real; the A/B arms answer the dataset question, not production readiness):

1. Owner gate: pick the base (`Illustrious-XL-v2.0` pinned in
   `pipeline/configs/models.yaml` vs the WAI style-match checkpoint — they
   cannot cross) and confirm the A/B go.
2. Two 1-GPU parallel sweeps (`CUDA_VISIBLE_DEVICES=0/1`), NOT DDP — per the
   Topic-4 cross-check and `docs/planning/roadmap-proposals/research-phase-roadmap.md`.
3. `bash game/tools/art/lora_training/train_lora.sh --gpus 1 <arm_dir>/images <out>`
   with `COMFYUI_MODELS=$HOME/ComfyUI-Installs/ComfyUI/ComfyUI/models`
   (#145 fixed the default; `CACHE_TE=0` enables caption augmentation for
   these small arms — recommended here).
4. Eval per arm: the 7-probe grid (unseen outfit, unseen background,
   no-trigger bleed control) on the shared held-out files, scored advisory
   with **RT-DETR (Apache-2.0) as the face-crop default** — the
   `lbpcascade_animeface` repo ships no licence file (verified 2026-11-24,
   Topic-4 cross-check M2) and must not anchor the eval path. DINOv2/SigLIP/
   LPIPS metrics per the Topic-4 file, owner 0–4 ratings in Inspect.

## Explicit exclusions

- The 174+ `Kegareboshi - 02 …png` third-party anime frames in the same
  directory are **NOT in the manifest and must never enter a Charlotte arm**
  (third-party IP; roadmap and Topic-4 both flag this). The prep tool reads
  only manifest rows — keep it that way.
