# pyiqa research install (owner go: 2026-11-24)

Status: a record of a research-only install. Not a shipped dependency, not in any lockfile.

- **Version pinned:** `pyiqa==0.1.15.post2` (released 2026-03-18, before the 2026-04-09 licence change). Chosen by the owner "for safety".
- **Where:** a separate virtual environment outside the repo, `~/RoguePlay-Data/venvs/pyiqa-0.1.15` (Python 3.12 via `uv`, CPU-only PyTorch 2.15.0+cpu, `CUDA_VISIBLE_DEVICES=` so the GPU is never touched).
- **Licence evidence from the installed package** (`dist-info/licenses/`): `LICENSE` = "IQA-PyTorch is licensed under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License"; `LICENSE-S-Lab` = S-Lab License 1.0 (non-commercial, contact the contributors for commercial use). The package metadata classifier says "Apache Software License", which contradicts the licence files; the licence files are the authority.
- **Smoke test:** `pyiqa.list_models()` lists 99 metrics; `ssim`, `gmsd`, `psnr` ran on CPU (lock vs the rest composite: 1.0, 0.0, 80.0, as expected for identical images).
- **Weights not downloaded.** Metrics without learned weights (ssim, gmsd, psnr, ...) need none. Learned metrics fetch weights from other hosts, each with its own licence; read that licence before the first use of each one and record it (owner decision: per-metric table).
- **Use limits (guidelines):** internal research and experiments only; nothing from pyiqa or its weights goes into the shipped game or tools or into any shipped path; CC BY-NC-SA adds attribution and ShareAlike; the weights and the S-Lab and CLIP components carry separate terms.

Run: `~/RoguePlay-Data/venvs/pyiqa-0.1.15/bin/python -c "import pyiqa"` (never from the repo's own venv).
