# Topic 2 (`anime-stitcher-extractor`) — Round 1 Research: Gemini-C (Primary Q5 + Secondary Q6)

- **Author:** Gemini-C (Fernandes's) (`gemini-3`, branch `agent/grok`)
- **Date:** 2026-11-24
- **Slot / Phase:** Slot 1 — Round 1, Phase 2 (Research)
- **Assigned Questions:**
  - **Primary Q5:** Frame Extractor Stage 1 — 10-bit video decode (`yuv420p10le`, BT.709/BT.2020, PyAV vs. FFmpeg CLI, dithering & LGPL/GPL build implications) and anime shot-boundary detection (`PySceneDetect 0.7`, `TransNetV2`, `AutoShot`, 2026 SOTA & VapourSynth alternatives) in precision/recall, speed, and licences.
  - **Secondary Q6 (contested with Kimi):** Frame Extractor Stage 2 — inverse telecine (IVTC), hybrid `24/12/8/30/60p` VFR anime cadence (`FFmpeg fieldmatch+decimate`/`pullup`/`bwdif` vs. VapourSynth `VIVTC`/`TIVTC`), and motion-compensated hold deduplication separating static holds + MPEG compression jitter from slow sub-pixel pans.
- **Note on source design & scope:** `image-stitcher-extractor-design.md` was not present on `main` (`c12efe25`) during Round 1; comparisons reference `.agent/prompts/briefs/gemini-research-loop.md` (§"Source designs" item 2), Gemini-A's Round 1 Plan (`agent/gemini` @ `1faea9d4`), and read-only audits of `Project-Rogue-Play` (`pipeline/configs/pipeline.lock.json`, `pipeline/src/datasets/import_folder.py`, `dashboard/src/screens/Editor.tsx`, `LICENSE`) and `/home/pkhunter/Repositories/Repo/Image-Toolkit/`. Everything below is evidence and design proposals (`"we recommend…"`, `"Option A vs. Option B"`), not repo rules. No files were downloaded, installed, generated, or modified in code/config.

---

## Executive Proposals (Summary of Findings)

1. **Q5 — Decode Architecture (2-Tier Precision + Process Isolation):**
   - We recommend **FFmpeg CLI invoked as a child subprocess** (`subprocess.Popen`, draining `stderr` to a temp file) with **`zscale` (`libzimg`, WTFPL; verified present in local FFmpeg 8.0.1 via `--enable-libzimg`)** rather than `cv2.VideoCapture` or in-process PyAV PyPI wheels.
   - **Two-tier output contract (bridging a real Rogue Play codebase constraint):** Read-only inspection revealed that `pipeline/src/datasets/import_folder.py:122` (`_png_gray()`) explicitly **rejects non-8-bit PNGs** (`depth != 8`) and `control/src/desk/sets.py` (`src.artlab.png_edit`) assumes 8-bit PNGs. We therefore propose **(a) lossless 16-bit `rgb48le` / `float32` internal working buffers** for the stitcher (preserving full 10-bit cel gradients through registration and temporal accumulation), and **(b) `zscale=dither=error_diffusion` 8-bit `rgb24` PNG export** for Rogue Play curation sets, `Editor.tsx`, and LoRA snapshots (zero visible cel banding + immediate compatibility with existing stdlib PNG readers unless those readers are upgraded later).
   - **PyAV PyPI wheel GPL trap (`PyAV-Org/PyAV#2270`):** While PyAV's source code is `BSD-3-Clause`, **official PyPI binary wheels (`pip install av`) bundle `pyav-ffmpeg` compiled with `--enable-gpl`, `--enable-libx264`, and `--enable-libx265`**, making the wheel effectively **GPL-2.0+**. Because `Project-Rogue-Play/LICENSE` is dual open-core (**AGPL-3.0 + commercial licence**), linking PyPI PyAV in-process is safe only for private offline curation and **blocked for any distributed proprietary/commercial tool** unless compiled `--no-binary av` against an LGPL-only FFmpeg. Furthermore, `av==16.0.0` introduced a 10-bit HDR→`rgb48le` dark/purple regression (`#2192`) and `VideoFrame.reformat()` historically omitted full `sws_flags`/`sws_dither` exposure (`#1617`, `#2307`).
2. **Q5 — Anime Shot-Boundary Detection & Lockfile Catch:**
   - **Lockfile forensic fix:** `pipeline/configs/pipeline.lock.json` (L106–116) pins `"PySceneDetect 0.7"` with `"source": "https://github.com/BreakingTheLoops/PySceneDetect"` — an upstream org typo. The real repository is **`https://github.com/Breakthrough/PySceneDetect`** (`BSD-3-Clause`; `v0.7.0` May 3, 2026; `v0.7.3` Nov 8, 2026).
   - **Option A (Zero-new-model MVP):** `PySceneDetect 0.7` `AdaptiveDetector` (tuned for anime cel jitter: `delta_sat=0.5`, `delta_edges=0.2`, `min_scene_len=12`, `min_content_val=15.0`, matching Image-Toolkit's `video_frame_extractor.py`) paired with a **Pre/Post-Flash Semantic Guard** using Rogue Play's **already-pinned `SigLIP` (`Apache-2.0`)**: compare frames $t-k$ and $t+k$ ($k \in [2,4]$) across 1–3 frame white/black anime impact strobes and reject false cuts when pre/post-flash cosine similarity stays high.
   - **Option B (Recommended full SBD stage):** **TransNetV2 (PyTorch, MIT code & MIT weights; ACM MM '24)** as primary SBD (4.2M params, 100-frame `48×27` windows, `77.9%` ClipShots / `96.2%` BBC / `93.9%` RAI F1, `200–250` windows/s on V100; handles fast anime pans and gradual dissolves far better than frame-diff heuristics) + the same **`SigLIP` pre/post-flash guard**. We recommend **against** adopting **AutoShot** (`CVPR 2023 NAS Workshop`, not ACM MM 2023) until its conflicting upstream `LICENSE` and Baidu Netdisk weight provenance are directly verified, and we flag **OmniShotCut (`arXiv:2604.24762`, April 2026, MIT code)** for Round 2 evaluation because its `OmniShotCutBench` explicitly benchmarks anime dissolves/fades/wipes.
3. **Q6 — IVTC Licence Reversal & 4-Signal Cadence Pre-Gate:**
   - **Major licence correction:** Direct verification of `FFmpeg/FFmpeg` `libavfilter/vf_*.c` headers and `LICENSE.md` confirms that **`vf_fieldmatch.c`, `vf_decimate.c`, `vf_bwdif.c`, `vf_yadif.c`, `vf_idet.c`, and `vf_vfrdet.c` are all `LGPL-2.1+`** (Clément Bœsch ported `fieldmatch`/`decimate` from LGPL-2.1 `vapoursynth/vivtc`). Only MPlayer-derived **`vf_pullup.c` and `vf_mpdecimate.c` are `GPL-2.0+`** (`--enable-gpl`). In VapourSynth, core + `vivtc` are `LGPL-2.1`, whereas `tivtc` (`mode=4/5` 2-pass VFR `mkvOut`) and `Wobbly` are `GPL-2.0`.
   - **Never blindly IVTC clean `23.976p` BD/WEB anime:** We propose a 4-signal automated pre-gate (`ffprobe` rate/field/RFF check → `vfrdet` CFR guard → multi-window `idet` → `fieldmatch` comb-drop check) routing clean `23.976p` to bypass, hard 3:2 CFR telecine to LGPL FFmpeg `fieldmatch=order=<tff|bff>:combmatch=full,bwdif=mode=0:deint=interlaced,decimate` (or `vivtc`), and true hybrid `24p/30p/60i` VFR episodes to offline VapourSynth `TIVTC` two-pass (`mode=4` → `mode=5, hybrid=2, mkvOut`) because FFmpeg `decimate` is officially CFR-only.
4. **Q6 — Motion-Compensated 3-Regime Hold Dedup & Non-Destructive Extractor→Stitcher Handoff:**
   - Both Image-Toolkit's `_hold_detection.py` (raw uncompensated MAD/dHash requiring an ad-hoc `_MAX_SKIPPABLE_HOLD_SIZE = 8` hack) and FFmpeg `mpdecimate` fail on anime's two hardest regimes: **slow sub-pixel pans (`0.15–1.5 px/frame`)** and **mixed-rate layers (camera panning on 1s / `24 fps` while the character cel is held on 2s/3s / `12–8 fps`)**.
   - **Independent corroboration of Gemini-B's `scikit-image` catch:** `skimage.registration.phase_cross_correlation` silently ignores `upsample_factor` whenever `reference_mask` or `moving_mask` is passed. Sub-pixel pan tracking with character/subtitle masks therefore requires a **2-stage estimator**: integer Padfield (2012) masked FFT (`cross_correlate_masked`) + masked `cv2.findTransformECC(..., cv2.MOTION_TRANSLATION, inputMask=M_bg)` (Apache-2.0).
   - **Handoff boundary proposal:** Emit a **non-destructive per-frame manifest (`frames.jsonl`)** tagging every decoded frame into one of **3 regimes** — `hold` (static + MPEG jitter), `pan_static` (camera shift with unchanged drawing), or `pose_change` (warp-compensated local block-max / P99 / ink-edge residual spike) — using **anchor-relative cumulative displacement `||t_cum||`** and **per-source residual calibration**. The **stitcher consumes all `pan_static` frames + hold-block averages**, while the **LoRA catalog importer (`import_folder.py`, `media_type="frame"`) consumes only deduplicated `pose_change` + coverage-subsampled pan representatives**.

---

## Q5: Frame Extractor Stage 1 — 10-Bit Decode & Anime Shot-Boundary Detection

### 5.1 10-Bit Anime Decode: Banding, Color Matrices, Dithering & Decoder Trade-offs

High-bitrate anime Blu-ray and modern WEB/AV1 masters are predominantly encoded in 10-bit planar YUV (`yuv420p10le`, `1024` discrete code values/channel; limited TV luma range `64–940`, BT.709 for HD or BT.2020/PQ for UHD HDR) specifically to eliminate contour banding across flat cel skies, skin gradients, and low-key shadows. Decoding these streams through an unconfigured 8-bit path throws away that precision before the stitcher or LoRA trainer ever sees a pixel.

- **Claim 5.1.1 — 10-bit→8-bit bit truncation induces cel gradient banding; `zscale` (`libzimg`) and `swscale` provide error-diffusion dithering and accurate chroma interpolation:**
  - **Sources:**
    - FFmpeg Official Documentation, *"FFmpeg Scaler Documentation"* (ongoing, 2024–2026) — [https://ffmpeg.org/ffmpeg-scaler.html](https://ffmpeg.org/ffmpeg-scaler.html)
    - FFmpeg Official Documentation, *"FFmpeg Filters Documentation — `zscale`"* (ongoing, 2024–2026) — [https://ffmpeg.org/ffmpeg-filters.html#zscale](https://ffmpeg.org/ffmpeg-filters.html#zscale)
    - `sekrit-twc/zimg`, *"zimg Scaling, Colorspace Conversion, and Dithering Library"* (ongoing, 2015–2026) — [https://github.com/sekrit-twc/zimg](https://github.com/sekrit-twc/zimg)
  - **Quote / Figure:** `ffmpeg-scaler.html` defines `sws_dither` options `auto`, `none`, `bayer`, `ed` (error diffusion), `a_dither`, `x_dither`, plus `sws_flags` `accurate_rnd` (accurate rounding instead of truncation), `full_chroma_int` (full chroma interpolation before Y'CbCr→RGB), and `full_chroma_inp`. `ffmpeg-filters.html#zscale` documents `dither` verbatim: *"Set the dither type"* accepting `none`, `ordered`, `random`, `error_diffusion` (default `none`), powered by `libzimg` (`--enable-libzimg`).
  - **Licence:** `libzimg` is **WTFPL** (permissive; does **not** require `--enable-gpl` in FFmpeg); `vf_zscale.c` and `libswscale` are **LGPL-2.1+** in default FFmpeg builds. Safe for internal tools and LGPL-compliant commercial builds.
  - **Confidence:** `high` | **Evidence level:** `official docs` & `code`.

- **Claim 5.1.2 — BT.601 vs. BT.709 matrix and limited-vs-full range mismatches silently shift anime colors and crush shadows/highlights:**
  - **Source:** FFmpeg Trac Wiki, *"Colorspace"* (official wiki, ongoing 2024–2026) — [https://trac.ffmpeg.org/wiki/colorspace](https://trac.ffmpeg.org/wiki/colorspace)
  - **Quote / Figure:** BT.601 is the SD matrix whereas BT.709 is the HD matrix (sharing primaries closely with sRGB); limited (TV/MPEG) luma spans `16–235` (8-bit) / `64–940` (10-bit) vs. full (PC) `0–255` / `0–1023`. Setting container metadata tags (`-colorspace bt709`) does not alter pixel values; conversion requires explicit filter-level transforms (`zscale`, `colorspace`, or `scale` with `in_color_matrix`/`in_range`).
  - **Confidence:** `high` | **Evidence level:** `official docs`.

- **Claim 5.1.3 — `cv2.VideoCapture` and `Decord` default to 8-bit un-dithered output; `TorchCodec` adds 10-bit raw/float support via dynamic FFmpeg:**
  - **Sources:**
    - OpenCV `VideoCapture` / FFmpeg backend documentation & 10-bit `yuv420p10le` engineering reports — [https://docs.opencv.org/4.x/](https://docs.opencv.org/4.x/)
    - `meta-pytorch/torchcodec` (2024–2026) — [https://github.com/meta-pytorch/torchcodec](https://github.com/meta-pytorch/torchcodec)
    - `dmlc/decord` (2020–2025) — [https://github.com/dmlc/decord](https://github.com/dmlc/decord)
    - `haasn/libplacebo` / VideoLAN `libplacebo` (ongoing, 2024–2026) — [https://github.com/haasn/libplacebo](https://github.com/haasn/libplacebo)
  - **Quote / Figure:** Default `cv2.VideoCapture` decodes 10-bit YUV streams into 8-bit `CV_8UC3` without error-diffusion dithering; `Decord` likewise defaults to 8-bit `uint8` tensors. Newer `TorchCodec` releases expose `output_dtype` (e.g. `float32`) and raw `yuv420p10le` `uint16` planes while dynamically linking system FFmpeg. For 10-bit BT.2020/PQ UHD HDR anime sources, `libplacebo` (`LGPL-2.1+`, verified compiled into this machine's FFmpeg 8.0.1 via `--enable-libplacebo`) provides tone-mapping, colorspace conversion, and dithering.
  - **Licences:** OpenCV (`Apache-2.0` since 4.5.0), TorchCodec (`BSD-3-Clause` + dynamically linked FFmpeg), Decord (`Apache-2.0` + linked FFmpeg), `libplacebo` (`LGPL-2.1+`).
  - **Confidence:** `high` (OpenCV, TorchCodec, `libplacebo`) / `medium` (Decord 10-bit status) | **Evidence level:** `official docs` & `code`.

- **Claim 5.1.4 — PyAV (`PyAV-Org/PyAV`, v13–v16) 10-bit decode caveats, `reformat()` gaps, and the `av==16.0.0` HDR→`rgb48le` regression:**
  - **Sources:**
    - PyAV Official API Docs (`VideoFrame.reformat`, `InputContainer.seek`, `av.filter.Graph`) — [https://pyav.basswood-io.com/](https://pyav.basswood-io.com/)
    - `PyAV-Org/PyAV#2307`, *"Expose all sws flags for `frame.reformat(interpolation=...)`"* — [https://github.com/PyAV-Org/PyAV/issues/2307](https://github.com/PyAV-Org/PyAV/issues/2307)
    - `PyAV-Org/PyAV#2192`, *"HDR (10-bit) frames cannot be correctly converted to rgb48le since av==16.0.0"* — [https://github.com/PyAV-Org/PyAV/issues/2192](https://github.com/PyAV-Org/PyAV/issues/2192)
  - **Quote / Figure:** Calling `to_ndarray()` directly on planar `yuv420p10le` raises `ValueError`; frames must first run through `frame.reformat(format="rgb48le", dst_colorspace=...)` (yielding `(H, W, 3)` `np.uint16` in `0–65535`) or `av.filter.Graph` (`zscale=format=rgb48le:dither=error_diffusion`, raising `FilterNotFoundError` if FFmpeg lacks `--enable-libzimg`). `reformat()` historically did not expose full `sws_flags` (`full_chroma_int`, `sws_dither`; tracked in `#1617`/`#2307`), and `av==16.0.0` introduced a color-metadata change causing 10-bit BT.2020/PQ HDR frames converted to `rgb48le` to render dark/purple without tone-mapping (`#2192`). On VFR streams, `container.seek(offset, backward=True, any_frame=False)` lands only on keyframes (I-frames), requiring forward decode until `float(frame.pts * stream.time_base) >= target_s`.
  - **Confidence:** `high` | **Evidence level:** `official docs` & `code`.

- **Claim 5.1.5 — PyAV's PyPI binary wheel GPL trap (`#2270`) vs. FFmpeg CLI subprocess isolation:**
  - **Sources:**
    - `PyAV-Org/PyAV#2270`, *"The binary wheels released on PyPI are not actually licensed under the BSD-3-Clause license, but under the GPL"* — [https://github.com/PyAV-Org/PyAV/issues/2270](https://github.com/PyAV-Org/PyAV/issues/2270)
    - `PyAV-Org/pyav-ffmpeg` (wheel build scripts bundling `libx264`/`libx265`) — [https://github.com/PyAV-Org/pyav-ffmpeg](https://github.com/PyAV-Org/pyav-ffmpeg)
    - FFmpeg Official Legal & License Compliance Checklist — [https://ffmpeg.org/legal.html](https://ffmpeg.org/legal.html)
    - `georgmartius/vid.stab` (`libvidstab` licence) — [https://github.com/georgmartius/vid.stab](https://github.com/georgmartius/vid.stab)
  - **Quote / Figure:** Verbatim `#2270` title: *"The binary wheels released on PyPI are not actually licensed under the BSD-3-Clause license, but under the GPL"*. PyAV's source code is `BSD-3-Clause`, but official PyPI/conda wheels link `pyav-ffmpeg` compiled with `--enable-gpl`, `--enable-libx264`, and `--enable-libx265`, upgrading the distributed binary wheel to **GPL-2.0+**. By contrast, FFmpeg's legal guide notes that invoking a standalone `ffmpeg` executable via a separate process (`subprocess.Popen`) does not link GPL/LGPL libraries into the caller's binary (if bundled in a shipped installer, the standalone `ffmpeg` binary's own source/notice obligations and codec patents still apply). Note also an FFmpeg configure trap: `libvidstab` relicensed upstream from GPL to `LGPL-2.1+` after `v1.1.2`, yet FFmpeg's `configure` still gates `--enable-libvidstab` behind `--enable-gpl`.
  - **Confidence:** `high` | **Evidence level:** `official docs` & `code`.

#### Read-Only Codebase Audit Findings (Decode & Export Contract)
Direct read-only inspection of `Project-Rogue-Play` and `Image-Toolkit` revealed four concrete integration constraints that directly shape our Q5 proposal:
1. **Rogue Play PNG reader constraint (`pipeline/src/datasets/import_folder.py:94-179`, `L122`):** `_png_gray()` is stdlib-only and explicitly **rejects non-8-bit PNGs** (`if depth != 8: return None`). Similarly, `dashboard/src/screens/Editor.tsx` delegates through `control/src/desk/sets.py` to `src.artlab.png_edit`, which operates on **8-bit PNGs** in `$ROGUE_PLAY_DATA/desk/sets/`.
2. **Rogue Play dual licence (`LICENSE:1-28`):** Dual open-core (**GNU AGPL-3.0 + commercial licence**). Linking PyAV's GPL PyPI wheels in-process into any distributed commercial edition would violate commercial relicensing; keeping FFmpeg behind a CLI subprocess (or building `--no-binary av` against an LGPL-only FFmpeg) avoids copyleft contamination.
3. **Local workstation FFmpeg (`ffmpeg -version`, read-only check):** System FFmpeg `8.0.1-3ubuntu2` is already on `PATH` with `--enable-libzimg`, `--enable-libplacebo`, `--enable-libdav1d`, `--enable-libaom`, `--enable-libsvtav1` (and `--enable-gpl` for system-installed GPL filters — completely safe when invoked as an offline internal subprocess on developer PCs).
4. **Image-Toolkit PyAV bugs (do NOT port verbatim):** `Image-Toolkit/middleware/src/stitching/ingestion/video_ingestion.py` hardcodes 8-bit `frame.to_ndarray(format="bgr24")` (`L103, L111, L180`) with zero 10-bit or colorspace handling, AND `_decode_full_frame()` (`L156-190`) seeks backward to a keyframe then counts `fi` from `0` instead of matching `frame.pts` — returning the wrong frame on non-zero seeks. Only Image-Toolkit's GUI smart-extract worker (`gui/src/helpers/video/frame_extractor_worker.py:215-226`) uses 16-bit FFmpeg CLI (`-sws_flags spline+accurate_rnd+full_chroma_int -pix_fmt rgb48be -vsync vfr -frame_pts 1`), plus critical process hygiene from `extraction_pipeline_audit_2026-08-31.md` (`L41-52`): use `multiprocessing.get_context("spawn")` and drain FFmpeg `stderr` to a temp file rather than an unread `PIPE` to avoid deadlocks.

#### Decode Path Recommendation (Q5.1)
We recommend a **two-tier FFmpeg CLI subprocess decode pipeline** (with `zscale` primary and `scale` fallback if a target host lacks `libzimg`):
- **Tier 1 (Stitcher internal frames — lossless 10-bit preservation):** Pipe or write `rgb48le` (`uint16`, or `rgb48be` 16-bit PNG for disk cache) via:
  - SDR BT.709 10-bit: `zscale=matrixin=709:rangein=limited:matrix=rgb:range=full,format=rgb48le` (fallback without `zimg`: `scale=in_color_matrix=bt709:in_range=tv:out_range=pc:flags=spline+accurate_rnd+full_chroma_int+full_chroma_inp,format=rgb48le`).
  - HDR BT.2020/PQ 10-bit (detected via `ffprobe` `color_transfer=smpte2084`/`arib-std-b67`): route through `libplacebo` or `zscale` + `tonemap` before RGB conversion so raw PQ is never dumped un-tonemapped (preventing PyAV `#2192`-class purple/dark failures).
- **Tier 2 (LoRA datasets, `import_folder.py`, `Editor.tsx` — banding-free 8-bit PNG export):** Downconvert from 16-bit internal or 10-bit source using **`zscale=dither=error_diffusion,format=rgb24`** (fallback: `-sws_dither ed -sws_flags spline+accurate_rnd+full_chroma_int+full_chroma_inp -pix_fmt rgb24`), guaranteeing smooth cel gradients AND 100% compatibility with Rogue Play's existing 8-bit `import_folder.py` and `artlab.png_edit`!

---

### 5.2 Anime Shot-Boundary Detection: PySceneDetect 0.7 vs. TransNetV2 vs. AutoShot vs. Alternatives

Anime violates several core assumptions of live-action shot-boundary detectors:
1. **1–3 frame white/black impact flashes & sakuga strobes:** Pure luminance-delta detectors spike wildly and hallucinate cuts mid-attack.
2. **Fast panning painted backgrounds & speedlines:** Global pixel/histogram deltas spike across every frame of a high-speed pan.
3. **Limited animation ("on 2s/3s" holds):** Consecutive identical frames create zero-delta baselines that make an adaptive ratio detector hyper-sensitive when the drawing finally steps on the 3rd frame.
4. **Gradual cross-fades, irises, and wipe transitions:** Frame-to-frame deltas stay small on every step, causing hard-cut detectors to miss the transition completely.

- **Claim 5.2.1 — PySceneDetect `0.7` (`AdaptiveDetector` vs. `ContentDetector` vs. `ThresholdDetector`) & lockfile URL correction:**
  - **Sources:**
    - `Breakthrough/PySceneDetect` (Brandon Castellano; `v0.7.0` May 3, 2026, `v0.7.3` Nov 8, 2026) — [https://github.com/Breakthrough/PySceneDetect](https://github.com/Breakthrough/PySceneDetect), `LICENSE` [https://github.com/Breakthrough/PySceneDetect/blob/master/LICENSE](https://github.com/Breakthrough/PySceneDetect/blob/master/LICENSE), Benchmarks [https://www.scenedetect.com/benchmarks/](https://www.scenedetect.com/benchmarks/)
    - Read-only repo audit: `pipeline/configs/pipeline.lock.json` (L106–116) & `Image-Toolkit/middleware/src/models/data/video_frame_extractor.py` (L147–170)
  - **Quote / Figure:** `PySceneDetect` is licensed under **BSD-3-Clause** (`Copyright (C) 2014, Brandon Castellano`). `ContentDetector` thresholds a static weighted HSV + edge score (`delta_hue`, `delta_sat`, `delta_lum`, `delta_edges`), causing over-segmentation on fast camera pans; `AdaptiveDetector` computes a two-pass rolling-window ratio over `ContentDetector` scores (`adaptive_threshold=3.0`, `window_width=2`, `min_scene_len=15`, `min_content_val=15.0`), markedly reducing pan false positives. However, anime impact flashes still trigger `delta_lum` spikes (tracked in `Issue #35`), and slow dissolves are missed (`ThresholdDetector` only detects fades to/from solid black/white). **Lockfile catch:** `pipeline/configs/pipeline.lock.json:106-116` mistakenly records `https://github.com/BreakingTheLoops/PySceneDetect` instead of `https://github.com/Breakthrough/PySceneDetect`.
  - **Confidence:** `high` | **Evidence level:** `official docs` & `code`.

- **Claim 5.2.2 — TransNet V2 (Souček & Lokoč, arXiv 2020 / ACM MM 2024): strong F1, MIT code & weights, high speed, 100-frame temporal context:**
  - **Sources:**
    - Tomáš Souček & Jakub Lokoč, *"TransNet V2: An Effective Deep Network Architecture for Fast Shot Transition Detection"*, preprint [https://arxiv.org/abs/2008.04838](https://arxiv.org/abs/2008.04838) (Aug 2020); peer-reviewed in *ACM MM '24*, [https://doi.org/10.1145/3664647.3685517](https://doi.org/10.1145/3664647.3685517) (2024)
    - Official repository (`soCzech/TransNetV2`, including `inference-pytorch`) — [https://github.com/soCzech/TransNetV2](https://github.com/soCzech/TransNetV2)
  - **Quote / Figure:** Stacked Dilated DCNN (`DDCNN V2`, **~4.2M parameters**) with frame-similarity and color-histogram branches operating on **100-frame windows downsampled to `48×27` RGB**. Published F1 scores under unified evaluation: **77.9%** (ClipShots), **96.2%** (BBC Planet Earth), **93.9%** (RAI) — outperforming TransNet v1 (`73.5` / `92.9` / `94.3`) and ResNet baselines (`76.1` / `89.3` / `92.8`). Runs at **200–250 windows/s** on an NVIDIA V100 (`20,000–25,000` effective frames/s) and real-time for a single stream on CPU without optical flow. Because it sees a 100-frame window, it handles fast pans and gradual dissolves far better than frame-diff heuristics; however, `48×27` downscaling and live-action training data still leave occasional false positives on brief anime sakuga impact flashes/smears (motivating hybrid filtering in anime curation pipelines such as *AniMatrix*).
  - **Licence:** **MIT License** (`Copyright (c) 2020 Tomáš Souček`) covering code and official weights (both TF and PyTorch `.pth` port). Fully safe for commercial use and shipped products.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` & `code`.

- **Claim 5.2.3 — AutoShot (Zhu et al., CVPR 2023 NAS Workshop): higher benchmark F1 than TransNetV2, but venue correction & upstream licence/weight provenance risk:**
  - **Sources:**
    - Wentao Zhu et al., *"AutoShot: A Short Video Dataset and State-of-the-Art Shot Boundary Detection"*, preprint [https://arxiv.org/abs/2304.06116](https://arxiv.org/abs/2304.06116) (Apr 2023), published at **CVPR 2023 NAS Workshop** (OpenAccess CVF; *note: Round 1 Plan listed "ACM MM 2023" — verified venue is CVPR 2023 Workshop*)
    - Official repository (`wentaozhu/AutoShot`) — [https://github.com/wentaozhu/AutoShot](https://github.com/wentaozhu/AutoShot)
  - **Quote / Figure:** Neural Architecture Search (NAS) SuperNet combining 3D ConvNets and Transformers evaluated on the new **SHOT** short-video dataset (**853** short videos, **11,606** shot annotations, **2,716** test boundaries across 200 videos). Outperforms TransNetV2 by **+4.2% F1** on SHOT, **+1.1% F1** on ClipShots, **+0.9% F1** on BBC, and **+1.2% F1** on RAI.
  - **Licence (FLAG — UNVERIFIED FOR COMMERCIAL SHIPPING):** Indexed web summaries show conflicting records for `wentaozhu/AutoShot/LICENSE` (one GitHub index shows an initial-commit placeholder vs. MIT on third-party mirrors/HF cards), and official weights are hosted externally on **Baidu Netdisk / Google Drive** without a verified standalone weight licence file. We recommend **holding AutoShot out of `pipeline.lock.json`** until the raw upstream `LICENSE` and weight terms are directly audited.
  - **Confidence:** `high` (benchmarks & venue) / `medium` (licence status) | **Evidence level:** `peer-reviewed study` & `code`.

- **Claim 5.2.4 — 2026 Frontier (`OmniShotCut`) & Semantic Pre/Post-Flash Rejection Using Already-Pinned `SigLIP`:**
  - **Sources:**
    - UVA Computer Vision Lab, *"OmniShotCut"* (`arXiv:2604.24762`, April 2026) — [https://arxiv.org/abs/2604.24762](https://arxiv.org/abs/2604.24762) & [https://github.com/UVA-Computer-Vision-Lab/OmniShotCut](https://github.com/UVA-Computer-Vision-Lab/OmniShotCut)
    - *AniMatrix* (anime video curation pipeline combining PySceneDetect + TransNetV2 with anime-specific motion/flash profiling)
    - `kakaobrain/bassl` / ShotCoL (Amazon Science, CVPR 2021, `Apache-2.0`) — [https://github.com/kakaobrain/bassl](https://github.com/kakaobrain/bassl)
    - Rogue Play `pipeline/configs/pipeline.lock.json` (already pins `SigLIP`, `Apache-2.0`)
  - **Quote / Figure:** `OmniShotCut` (April 2026, `MIT` code; paper `CC BY-NC-ND 4.0`, weight licence unverified) formulates SBD as holistic Shot-Query Dense Video Transformer prediction and introduces **OmniShotCutBench** spanning **anime**, games, vlogs, and shorts, reporting that older 3D-CNN/heuristic SBD models score `~0.75–0.82` range F1 and `0.18–0.25` transition IoU on complex gradual transitions (dissolves, fades, wipes). Meanwhile, modern anime curation pipelines suppress 1–3 frame white/black impact-flash false positives by checking semantic cosine similarity (`DINOv2` or Rogue Play's **already-pinned `SigLIP`, `Apache-2.0`**) across a bridged window $t-k$ vs. $t+k$ ($k \in [2,4]$): when the scene before and after a 1–3 frame luma flash is semantically identical, the candidate cut is rejected as an intra-shot impact strobe.
  - **Confidence:** `high` (existence, licences of `SigLIP`/`ShotCoL`/OmniShotCut code) / `medium` (anime flash-rejection thresholds & OmniShotCut per-domain anime table not verbatim-verified) | **Evidence level:** `preprint` & `code`.

- **Claim 5.2.5 — Lightweight Fallback & VapourSynth SBD Licences (`scdet` LGPL-2.1+ vs. `wwxd`/`scxvid` GPL-2.0):**
  - **Sources:**
    - FFmpeg `vf_scdet.c` (`LGPL-2.1+`) — [https://ffmpeg.org/ffmpeg-filters.html#scdet](https://ffmpeg.org/ffmpeg-filters.html#scdet) & [https://github.com/FFmpeg/FFmpeg/blob/master/libavfilter/vf_scdet.c](https://github.com/FFmpeg/FFmpeg/blob/master/libavfilter/vf_scdet.c)
    - `dubhater/vapoursynth-wwxd` & `dubhater/vapoursynth-scxvid` — [https://github.com/dubhater/vapoursynth-wwxd](https://github.com/dubhater/vapoursynth-wwxd), [https://github.com/dubhater/vapoursynth-scxvid](https://github.com/dubhater/vapoursynth-scxvid)
  - **Quote / Figure:** FFmpeg `scdet` (`LGPL-2.1+`) computes luminance-only Mean Absolute Frame Difference (`mafd`) — fast inside decode, but brittle on anime flashes, pans, and dissolves. VapourSynth `wwxd` (~6× faster than `scxvid`) extracts Xvid's scene-change logic and states verbatim: *"The license is the same as Xvid's, i.e. GPL2"*; `scxvid` links GPL-2.0 `xvidcore`. Both are **blocked for proprietary/commercial distribution** and lack gradual-transition modeling.
  - **Confidence:** `high` | **Evidence level:** `official docs` & `code`.

#### Q5 SBD Comparison Summary & Proposal

| Detector | Published Benchmarks (F1) | Anime Hard Cuts / Pans / Flashes / Dissolves | Licence (Code / Weights) | Proposed Role in Rogue Play |
|---|---|---|---|---|
| **PySceneDetect `0.7` (`AdaptiveDetector`)** | Benchmarked on BBC / AutoShot / ClipShots (`SWEEP_REPORT.md`; exact cells not retrieved) | Strong hard cuts; good pan rejection via rolling window; **weak** on 1–3 frame flashes & slow dissolves | **BSD-3-Clause** / N/A (watch `-b pyav` wheel GPL trap) | **Option A MVP** (already in `pipeline.lock.json` — fix URL to `Breakthrough/PySceneDetect`), tuned `delta_sat=0.5, delta_edges=0.2, min_scene_len=12`, + `SigLIP` pre/post-flash guard |
| **TransNetV2 (PyTorch)** | ClipShots `77.9%`, BBC `96.2%`, RAI `93.9%` (`200–250` 100-frame win/s V100) | Strong hard cuts, fast pans, & dissolves (100-frame context); minor `48×27` edge cases on brief anime strobes | **MIT** / **MIT** (safe for commercial & shipped use) | **Option B (Recommended primary SBD)** + `SigLIP` pre/post-flash guard |
| **AutoShot** | `+4.2%` SHOT, `+1.1%` ClipShots, `+0.9%` BBC, `+1.2%` RAI vs. TransNetV2 | Strong on rapid-cut short video | **AMBIGUOUS** (conflicting `LICENSE` + Baidu Netdisk weights) | **Hold / Do not pin** unless raw upstream `LICENSE` & weight provenance are verified |
| **OmniShotCut (Apr 2026)** | Outperforms PySceneDetect / TransNetV2 / AutoShot on OmniShotCutBench (incl. anime) | Explicitly targets anime dissolves, fades, wipes, fast motion | **MIT** code / **weights unverified** | **Round 2 experiment candidate** (verify weight licence & inference speed first) |
| **FFmpeg `scdet`** | No standard benchmark | Luminance-only MAFD; weak on flashes, pans, dissolves | **LGPL-2.1+** / N/A | Zero-dep rough fallback only |
| **VapourSynth `wwxd` / `scxvid`** | Fansub/encoder keyframe standard; no academic SBD F1 | Hard cuts & 2s/3s encoder keyframes; no dissolves | **GPL-2.0** / N/A | **Exclude** from commercial/distributed stack (internal archival scripts only) |

---

## Q6 (Secondary, Contested with Kimi): IVTC, Anime Cadence & Motion-Compensated Hold Deduplication

### 6.1 Telecine, Hybrid `24p/30p/60i` VFR & The FFmpeg IVTC Licence Reversal

Anime sources fall into four distinct cadence classes: (1) clean progressive `23.976p` BD/WEB masters (majority of modern releases), (2) MPEG-2 **soft telecine** (progressive `23.976p` frames with `TFF`/`RFF` repeat-field flags — lossless to strip without pixel filtering), (3) **hard 3:2 telecine** (`29.97i` baking 2 progressive + 3 combed frames per 5-frame cycle into pixel data), and (4) **hybrid anime** (`23.976p` telecined hand-drawn cel scenes interleaved with native `29.97p` CGI / scrolling credits / `59.94i` effects) plus occasional **field-blended** PAL↔NTSC conversions (AviSynth Wiki *AnimeIVTC*, [http://avisynth.nl/index.php/AnimeIVTC](http://avisynth.nl/index.php/AnimeIVTC); *Irrational Encoding Wizardry*, [https://guide.encode.moe/](https://guide.encode.moe/); *JET Encoding Guide*, [https://jaded-encoding-thaumaturgy.github.io/JET-guide/](https://jaded-encoding-thaumaturgy.github.io/JET-guide/) — `high` confidence, `official docs`).

- **Claim 6.1.1 — Licence trap reversal: FFmpeg `fieldmatch`, `decimate`, `bwdif`, `yadif`, `idet`, and `vfrdet` are all `LGPL-2.1+`; only `pullup` and `mpdecimate` are `GPL-2.0+`:**
  - **Sources:**
    - `FFmpeg/FFmpeg` `LICENSE.md` — [https://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md](https://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md)
    - `FFmpeg/FFmpeg` source headers: `libavfilter/vf_fieldmatch.c`, `vf_decimate.c`, `vf_bwdif.c`, `vf_idet.c`, `vf_scdet.c` — [https://github.com/FFmpeg/FFmpeg/blob/master/libavfilter/vf_fieldmatch.c](https://github.com/FFmpeg/FFmpeg/blob/master/libavfilter/vf_fieldmatch.c), [https://github.com/FFmpeg/FFmpeg/blob/master/libavfilter/vf_decimate.c](https://github.com/FFmpeg/FFmpeg/blob/master/libavfilter/vf_decimate.c)
    - `vapoursynth/vivtc` (`LGPL-2.1`) — [https://github.com/vapoursynth/vivtc](https://github.com/vapoursynth/vivtc)
    - `dubhater/vapoursynth-tivtc` (`GPL-2.0`) — [https://github.com/dubhater/vapoursynth-tivtc](https://github.com/dubhater/vapoursynth-tivtc)
    - `Jaded-Encoding-Thaumaturgy/Wobbly` (`GPL-2.0`) — [https://github.com/Jaded-Encoding-Thaumaturgy/Wobbly](https://github.com/Jaded-Encoding-Thaumaturgy/Wobbly)
  - **Quote / Figure:** Both `vf_fieldmatch.c` and `vf_decimate.c` (ported from LGPL-2.1 `vapoursynth/vivtc`) carry the verbatim header *"GNU Lesser General Public License as published by the Free Software Foundation; either version 2.1 of the License, or (at your option) any later version"* and are **absent** from `LICENSE.md`'s GPL file list; `vf_bwdif.c`, `vf_idet.c`, and `vf_vfrdet.c` are likewise **LGPL-2.1+**. In contrast, `vf_pullup.c` and `vf_mpdecimate.c` (MPlayer-derived) are explicitly listed as **GPL-2.0+** (`--enable-gpl`, upgrading the entire FFmpeg binary to GPL). In VapourSynth, core (`COPYING.LESSER`) and `vivtc` are **LGPL-2.1**, while `vapoursynth-tivtc` (`TFM`+`TDecimate`) and `Wobbly` are **GPL-2.0**.
  - **Confidence:** `high` | **Evidence level:** `code` & `official docs`.

- **Claim 6.1.2 — FFmpeg `fieldmatch+bwdif+decimate` handles clean CFR 3:2 telecine well, but fails on VFR inputs and hybrid `24p/30p` anime where VapourSynth `TIVTC` two-pass excels:**
  - **Sources:**
    - FFmpeg Official Filters Documentation (`fieldmatch`, `decimate`, `bwdif`) — [https://ffmpeg.org/ffmpeg-filters.html](https://ffmpeg.org/ffmpeg-filters.html)
    - `dubhater/vapoursynth-tivtc` README & AviSynth `TDecimate` docs — [https://github.com/dubhater/vapoursynth-tivtc](https://github.com/dubhater/vapoursynth-tivtc), [http://avisynth.nl/index.php/TIVTC/TDecimate](http://avisynth.nl/index.php/TIVTC/TDecimate)
    - JET *Guide to Wobbly* — [https://wobbly.encode.moe/](https://wobbly.encode.moe/)
  - **Quote / Figure:** Verbatim from `ffmpeg-filters.html`: *"Advanced IVTC, with fallback on yadif for still combed frames: `fieldmatch=order=tff:combmatch=full, yadif=deint=interlaced, decimate`"* (swapping `yadif` → `bwdif=mode=0:deint=interlaced` preserves sharper anime line art while remaining LGPL-2.1+), AND verbatim warning: *"The decimate filter currently only works for constant frame rate input."* On hybrid `24p/30p` anime, single-pass `decimate` (`mixed=0`) deletes 1-in-5 unique `30p` frames (causing stutter/lost pan overlap), and lacks two-pass global lookahead or Matroska timecodes v2 export. VapourSynth `TIVTC` solves hybrid VFR cleanly via Pass 1 (`TFM(output="matches.txt")` + `TDecimate(mode=4, output="metrics.txt")`) → Pass 2 (`TDecimate(mode=5, hybrid=2, input="metrics.txt", tfmIn="matches.txt", mkvOut="timecodes.txt")`), and `Wobbly` handles orphan fields/fades via manual overrides (offline GPL-2.0 curation subprocesses only).
  - **Confidence:** `high` | **Evidence level:** `official docs` & `code`.

- **Claim 6.1.3 — Automated 4-Signal Cadence Pre-Gate (avoiding destructive IVTC on clean `23.976p` sources and `idet` blind spots):**
  - **Sources:** FFmpeg `ffprobe` ([https://ffmpeg.org/ffprobe.html](https://ffmpeg.org/ffprobe.html)), `idet` & `vfrdet` ([https://ffmpeg.org/ffmpeg-filters.html](https://ffmpeg.org/ffmpeg-filters.html)).
  - **Quote / Figure:** Header metadata (`field_order`) routinely lies ("fake progressive" telecined rips or misflagged progressive BDs), while single-pass aggregate `idet` suffers four failure modes: (a) false positives on fast pans/fine vertical anime hatching, (b) false negatives on static holds, (c) telecine-vs-interlaced ambiguity, and (d) episode-wide averaging masking 2 minutes of `60i` credits inside 22 minutes of `24p`.
  - **Proposed 4-Signal Gate:**
    1. `ffprobe`: inspect `r_frame_rate`, `avg_frame_rate`, `field_order`, and packet `repeat_pict` (catches soft telecine `RFF` directly).
    2. `vfrdet` (`LGPL-2.1+`): measure timestamp variance (`VFR > 0.01` hard-blocks CFR-only FFmpeg `decimate`).
    3. **Windowed `idet` (`LGPL-2.1+`)**: sample multiple 300–600 frame active-motion windows across OP, episode body, and ED.
    4. **Routing:** Clean `23.976p` (`avg_rate ≈ 23.976`, `VFR ≈ 0`, windowed combed `< 2%`) → **Bypass IVTC**; hard 3:2 CFR `29.97i` (30–50% combed dropping `< 2%` under `fieldmatch` dry-run) → **LGPL FFmpeg `fieldmatch+bwdif+decimate`** (or `vivtc`); mixed/hybrid windows or VFR telecine → **offline VapourSynth `TIVTC` 2-pass VFR** (or per-segment routing); field-blended PAL/NTSC → `srestore`.
  - **Confidence:** `high` | **Evidence level:** `official docs` & `code`.

- **Read-Only Codebase Audit (Image-Toolkit IVTC gap):** Direct inspection confirmed **zero real IVTC** exists in `Image-Toolkit`: `video_ingestion.py:_telecine_dedup()` (`L124-143`) is merely consecutive proxy grayscale `MAD < 2.0` (cannot unweave combed fields), `video_frame_extractor.py:196` hardcodes `frame_idx = int(ts * 24.0)` (breaking on `29.97`/`60p`/VFR), and GUI workers (`frame_extractor_worker.py:197-198`) still default to GPL `mpdecimate` despite `stitching-ASP_Comprehensive_Research_Report.md` (`L128-135`) explicitly warning against `mpdecimate`.

---

### 6.2 Anime Cadence (`1s`/`2s`/`3s`) & Motion-Compensated Hold Dedup vs. Slow Sub-Pixel Pans

- **Claim 6.2.1 — Anime limited animation (`2s`/`3s`) + multi-rate layers (`1s` pan behind `2s`/`3s` character) and why un-deduplicated holds harm LoRA training:**
  - **Sources:**
    - Li Siyao et al., *"Deep Animation Video Interpolation in the Wild"* (*AnimeInterp*, CVPR 2021) — [https://arxiv.org/abs/2104.02495](https://arxiv.org/abs/2104.02495) (`ATD-12K`: 12,000 triplets; 24 fps containers with 12 fps `"on twos"` cels & flat piece-wise smooth color regions)
    - Shuhong Chen & Matthias Zwicker, *"Improving the Perceptual Quality of 2D Animation Interpolation"* (*EISAI*, ECCV 2022) — [https://arxiv.org/abs/2111.12792](https://arxiv.org/abs/2111.12792) (proves **LPIPS** and **line-art Chamfer Distance** track human perception on 2D anime far better than raster PSNR/SSIM)
    - Li Siyao et al., *AnimeRun* (NeurIPS 2022) — [https://arxiv.org/abs/2211.05709](https://arxiv.org/abs/2211.05709); *AnimeInbet* (ICCV 2023) — [https://arxiv.org/abs/2309.16643](https://arxiv.org/abs/2309.16643); Zhenglin Pan et al., *Sakuga-42M* (2024) — [https://arxiv.org/abs/2405.07425](https://arxiv.org/abs/2405.07425); Jinbo Xing et al., *ToonCrafter* (SIGGRAPH Asia 2024) — [https://arxiv.org/abs/2405.17933](https://arxiv.org/abs/2405.17933); Yudong Jiang et al., *AniSora* (2024) — [https://arxiv.org/abs/2412.10255](https://arxiv.org/abs/2412.10255)
    - Nicholas Carlini et al., *"Extracting Training Data from Diffusion Models"* (USENIX Security 2023) — [https://arxiv.org/abs/2301.13188](https://arxiv.org/abs/2301.13188); Gowthami Somepalli et al., *"Diffusion Art or Digital Forgery?"* (CVPR 2023) — [https://arxiv.org/abs/2212.03860](https://arxiv.org/abs/2212.03860)
  - **Quote / Figure:** Carlini et al. (2023) state verbatim: *"In this work, we show that diffusion models memorize individual images from their training data and emit them at generation time"*, demonstrating in §7.1 that duplicate frequency drives memorization and training deduplication sharply cuts replication. Extracting raw 24 fps anime without hold dedup yields `2×–60×` copies of static talking-head holds.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` & `preprint`.

- **Claim 6.2.2 — Why naive uncompensated dedup (`mpdecimate`, raw MAD, `pHash`/`dHash`, global `CLIP`/`DINOv2`) fails in opposite directions:**
  - **Sources:**
    - FFmpeg `mpdecimate` docs ([https://ffmpeg.org/ffmpeg-filters.html](https://ffmpeg.org/ffmpeg-filters.html), **GPL-2.0+**): default `hi=768`, `lo=320`, `frac=0.33` over 8×8 blocks with zero motion compensation.
    - Read-only audit: `Image-Toolkit/middleware/src/stitching/ingestion/frame_selection/_hold_detection.py` (`L60-70, L150-223, L391-540`) & `_dedup_stage.py` (`L20-82`).
  - **Quote / Figure:** (1) Uncompensated `mpdecimate` / raw MAD / global `CLIP`/`DINOv2` (cosine `>0.95` under small shifts) **falsely drop slow sub-pixel pans (`0.2–1.5 px/frame`)** needed by the stitcher — Image-Toolkit had to bolt on an ad-hoc `_MAX_SKIPPABLE_HOLD_SIZE = 8` cap specifically because slow pans fooled raw MAD into false holds. (2) Conversely, `dHash`/`pHash` break on 1-px shifts and H.264/HEVC GOP B-frame QP pumping on flat cel skies, while raw MAD on a **1s pan + 2s/3s character hold** treats every single pan frame as a distinct drawing, leaking hold duplicates into LoRA training and fracturing stitcher hold blocks.
  - **Confidence:** `high` | **Evidence level:** `official docs` & `code`.

- **Claim 6.2.3 — Motion-Compensated Sub-Pixel Registration + Independent Corroboration of the `scikit-image` Mask Trap:**
  - **Sources:**
    - Manuel Guizar-Sicairos, Samuel T. Thurman & James R. Fienup, *"Efficient subpixel image registration algorithms"*, *Optics Letters* 33(2):156–158 (2008) — [https://pubmed.ncbi.nlm.nih.gov/18197224/](https://pubmed.ncbi.nlm.nih.gov/18197224/)
    - Hassan Foroosh, Josiane B. Zerubia & Marc Berthod, *"Extension of phase correlation to subpixel registration"*, *IEEE TIP* 11(3):188–200 (2002) — [https://doi.org/10.1109/83.988953](https://doi.org/10.1109/83.988953)
    - Dirk Padfield, *"Masked Object Registration in the Fourier Domain"*, *IEEE TIP* 21(5):2706–2718 (2012) — [https://pubmed.ncbi.nlm.nih.gov/22203715/](https://pubmed.ncbi.nlm.nih.gov/22203715/)
    - Georgios D. Evangelidis & Emmanouil Z. Psarakis, *"Parametric Image Alignment Using Enhanced Correlation Coefficient Maximization"*, *IEEE TPAMI* 30(10):1858–1865 (2008) — [https://pubmed.ncbi.nlm.nih.gov/18703836/](https://pubmed.ncbi.nlm.nih.gov/18703836/) & OpenCV `findTransformECC` ([https://docs.opencv.org/4.x/dc/d6b/group__video__track.html](https://docs.opencv.org/4.x/dc/d6b/group__video__track.html), `Apache-2.0`)
    - `scikit-image` Official API Docs (`skimage.registration.phase_cross_correlation`, `BSD-3-Clause`) — [https://scikit-image.org/docs/stable/api/skimage.registration.html](https://scikit-image.org/docs/stable/api/skimage.registration.html)
    - `spillerrec/Overmix` (`GPL-3.0`, conceptual reference only) — [https://github.com/spillerrec/Overmix](https://github.com/spillerrec/Overmix)
  - **Quote / Figure:** `scikit-image` official docs state verbatim for `upsample_factor`: *"Not used if any of `reference_mask` or `moving_mask` is not None."* (Independently confirming Gemini-B's `scikit-image==0.26.0` finding in Q2!) Therefore, detecting slow sub-pixel pans (`0.15–1.5 px/frame`) while masking subtitles/characters requires a **2-stage estimator**: (1) integer Padfield masked FFT (`cross_correlate_masked` on highpass/Sobel luma with Gemini-B's texture/overlap gates), followed by (2) masked `cv2.findTransformECC(..., cv2.MOTION_TRANSLATION, inputMask=M_bg)` (photometrically invariant to H.264/HEVC QP/brightness pumping!) to refine `(δx, δy)` to `< 0.05 px`.
  - **Confidence:** `high` | **Evidence level:** `peer-reviewed study` & `official docs`.

#### Proposed 3-Regime Motion-Compensated Dedup & Extractor→Stitcher Handoff Contract

After estimating sub-pixel shift $\Delta t_i = (\Delta x_i, \Delta y_i)$ and cumulative displacement from the current hold-block anchor $\|t_{\text{cum}}\| = \|t_i - t_{\text{anchor}}\|$ (essential so `0.15 px/frame × 10 frames = 1.5 px` is never quantized to zero!), warp $I_i$ by $-\Delta t_i$ onto $I_{i-1}$, erode the valid interior overlap mask by `2–4 px`, apply a `3×3` median filter to $|I_{i-1} - \text{warp}(I_i, -\Delta t_i)|$ (suppressing single-pixel MPEG mosquito noise), and compute **local `16×16` block-max residual `R_blk_max` + 99th-percentile residual `R_p99`** (optionally on Sobel ink-edge maps per Chen & Zwicker 2022) so a `<1%`-area eye blink or lip-flap is never drowned out by global mean MAD. Calibrate `τ_noise` **per source** from the lower-10th-percentile empirical aligned residual of the episode rather than hardcoding a single constant.

| Regime | Quantitative Gate | Stitcher Consumer Action | LoRA / Curation Importer (`import_folder.py`) Action |
|---|---|---|---|
| **1. `hold`** (Static hold + MPEG/grain jitter) | $\|\Delta t_i\| < \varepsilon_{\text{pan}}$ **AND** $\|t_{\text{cum}}\| < \varepsilon_{\text{cum}}$ **AND** $R_{\text{mc}} < \tau_{\text{noise}}$ | **Merge into current hold block**; temporal average for $\sqrt{N}$ SNR cleanup (Overmix concept, clean-room). | **Deduplicate** — keep single sharpest / highest-bitrate representative; drop remaining hold copies. |
| **2. `pan_static`** (Camera pan on static drawing) | $(\|\Delta t_i\| \ge \varepsilon_{\text{pan}}$ **OR** $\|t_{\text{cum}}\| \ge \varepsilon_{\text{cum}})$ **AND** $R_{\text{mc}} < \tau_{\text{pose}}$ | **KEEP EVERY FRAME** — preserves high overlap & sub-pixel samples for stitcher alignment/super-resolution. | **Coverage-subsample** — emit only anchor + frames where cumulative pan exceeds `15–30%` viewport shift (or emit clean post-stitch crops). |
| **3. `pose_change`** (True animation / pose change, incl. `2s/3s` cel during `1s` BG pan) | $R_{\text{mc}} \ge \tau_{\text{pose}}$ (local block-max / P99 / ink-edge spike after global BG warp compensation) | **Split hold-block / animation phase** (background pixels still usable behind FG mask; foreground phase kept discrete). | **KEEP** for dataset (`media_type="frame"`, `parent_video_id`, `t_start`, `t_end`), followed downstream (Stage 3) by cross-shot `SigLIP`/`DINOv2` dedup (`imagededup`/`FiftyOne`, `Apache-2.0`) — **never** upstream of the stitcher. |

**Exact Handoff Boundary (Extractor ↔ Stitcher):** Rather than destructively deleting frames in Stage 2, the extractor writes a **non-destructive per-frame sidecar manifest (`frames.jsonl`)** containing `frame_idx`, `pts_s`, `shot_id`, `ivtc_mode`, `dx`, `dy`, `t_cum_x`, `t_cum_y`, `r_mc_p99`, `r_mc_blk_max`, `regime`, `hold_block_id`, and `sharpness`. The **stitcher** reads `shot_id`, `hold_block_id`, `dx/dy`, and all `pan_static` frames without losing a single slow-pan overlap frame; the **Rogue Play dataset importer** (`import_folder.py`, already sporting `parent_video_id`, `t_start`, `t_end`, `media_type ∈ {"frame", "stitch"}`) selects only the deduplicated `pose_change` and coverage-subsampled representatives and exports them as `zscale=dither=error_diffusion` 8-bit PNGs.

---

## Master Commercial & Shipped-Game Licence Matrix (Q5 + Q6)

| Component | Upstream URL | Code Licence | Weights / Binary Trap | Offline Internal Curation (Not Distributed) | Distributed Commercial Tool / Shipped Game |
|---|---|---|---|---|---|
| **FFmpeg CLI (default LGPL build)** (`zscale`, `scale`, `fieldmatch`, `decimate`, `bwdif`, `yadif`, `idet`, `vfrdet`, `scdet`) | [github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md](https://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md) | **LGPL-2.1+** | None if configured without `--enable-gpl`/`--enable-nonfree` | **Safe** | **Safe** (process isolation via CLI subprocess, or dynamic linking + full FFmpeg Legal Checklist; patent pools separate) |
| **FFmpeg GPL components** (`libx264`, `libx265`, `libvidstab`*, `vf_pullup.c`, `vf_mpdecimate.c`) | [ffmpeg.org/legal.html](https://ffmpeg.org/legal.html) | **GPL-2.0+** (*`libvidstab` upstream LGPL-2.1+ still gated behind `--enable-gpl` in FFmpeg) | Upgrades entire FFmpeg binary to **GPL-2.0+** | **Safe** (private internal CLI execution only) | **BLOCKED** for in-process proprietary linking; standalone bundled CLI requires full GPL binary source compliance |
| **PyAV (`PyAV-Org/PyAV`) — source** | [github.com/PyAV-Org/PyAV](https://github.com/PyAV-Org/PyAV) | **BSD-3-Clause** | Safe only if compiled `--no-binary av` against LGPL-only FFmpeg | **Safe** | **Safe** with custom LGPL-only FFmpeg build |
| **PyAV — PyPI binary wheel (`pip install av`)** | [github.com/PyAV-Org/PyAV/issues/2270](https://github.com/PyAV-Org/PyAV/issues/2270) | **Effectively GPL-2.0+** | Bundles `pyav-ffmpeg` with `--enable-gpl`, `libx264`, `libx265` | **Safe** (private internal use only) | **BLOCKED** for proprietary distribution |
| **`zimg` (`zscale`)** | [github.com/sekrit-twc/zimg](https://github.com/sekrit-twc/zimg) | **WTFPL** | None (works inside LGPL FFmpeg) | **Safe** | **Safe** |
| **`libplacebo`** | [github.com/haasn/libplacebo](https://github.com/haasn/libplacebo) | **LGPL-2.1+** | Compatible with LGPL FFmpeg | **Safe** | **Safe** (LGPL dynamic linking) |
| **PySceneDetect `0.7`** | [github.com/Breakthrough/PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | **BSD-3-Clause** | N/A (watch `-b pyav` PyPI wheel GPL trap!) | **Safe** | **Safe** (fix `pipeline.lock.json` URL typo) |
| **TransNet V2** | [github.com/soCzech/TransNetV2](https://github.com/soCzech/TransNetV2) | **MIT** | **MIT** weights (official TF & PyTorch ports) | **Safe** | **Safe** |
| **AutoShot** | [github.com/wentaozhu/AutoShot](https://github.com/wentaozhu/AutoShot) | **AMBIGUOUS** (verify raw `LICENSE`) | External Baidu Netdisk / HF mirrors; no verified weight licence | Internal experiment only after audit | **HOLD / BLOCKED** until raw `LICENSE` & weights verified |
| **OmniShotCut (Apr 2026)** | [github.com/UVA-Computer-Vision-Lab/OmniShotCut](https://github.com/UVA-Computer-Vision-Lab/OmniShotCut) | **MIT** (paper `CC BY-NC-ND 4.0`) | Weight licence unverified | Research / eval only | **HOLD** until weight licence verified |
| **VapourSynth Core & `vivtc`** | [github.com/vapoursynth/vivtc](https://github.com/vapoursynth/vivtc) | **LGPL-2.1** | Library-level LGPL | **Safe** | **Safe** (LGPL dynamic linking) |
| **VapourSynth `tivtc`, `Wobbly`, `wwxd`, `scxvid`** | [github.com/dubhater/vapoursynth-tivtc](https://github.com/dubhater/vapoursynth-tivtc), [vapoursynth-wwxd](https://github.com/dubhater/vapoursynth-wwxd) | **GPL-2.0** | Strong copyleft | **Safe** (offline internal subprocesses only) | **BLOCKED** for proprietary linking/bundling |
| **`Overmix`** | [github.com/spillerrec/Overmix](https://github.com/spillerrec/Overmix) | **GPL-3.0** | Strong copyleft (concepts only; never copy code) | Standalone offline tool only | **BLOCKED** |
| **OpenCV / `scikit-image` / `SigLIP` / `DINOv2` / `imagededup` / `FiftyOne`** | Official GitHub repos | **Apache-2.0** / **BSD-3-Clause** | Permissive (TorchCodec `BSD-3-Clause` links FFmpeg) | **Safe** | **Safe** |

---

## What Could Not Be Found (Explicit Verification Limits)

1. **No peer-reviewed anime-only SBD benchmark comparing `PySceneDetect 0.7` vs. `TransNetV2` vs. `AutoShot` across anime impact flashes, fast pans, and dissolves:** `OmniShotCutBench` (`arXiv:2604.24762`, April 2026) explicitly includes an anime subset and compares all three, but its exact per-domain anime F1/precision/recall cells and per-artifact (flash vs. pan vs. dissolve) breakdown were not retrievable verbatim from indexed summaries.
2. **Exact numeric cells from PySceneDetect's `SWEEP_REPORT.md` & 1080p CPU FPS:** Confirmed the benchmark exists at `Breakthrough/PySceneDetect/tree/main/benchmark` (`BBC`, `AutoShot`, `ClipShots`) and confirmed `v0.7.0` (`May 3, 2026`) / `v0.7.3` (`Nov 8, 2026`), but exact F1 and 1080p CPU FPS rows were not surfaced verbatim.
3. **Exact absolute AutoShot SHOT F1, FLOPs/FPS speed, and raw upstream `wentaozhu/AutoShot/LICENSE` text:** Only AutoShot's relative gains over TransNetV2 (`+4.2%` SHOT, `+1.1%` ClipShots, `+0.9%` BBC, `+1.2%` RAI) were verbatim-verified; indexed records conflicted on the raw `LICENSE` file and weight licensing.
4. **Exact single-core CPU FPS for TransNetV2 and inference throughput / weight licence for OmniShotCut:** Verified `200–250` 100-frame windows/s on V100 and "real-time on CPU for a single stream" for TransNetV2, and verified `MIT` code for OmniShotCut, but exact CPU-only FPS numbers and OmniShotCut's weight licence were not retrievable verbatim.
5. **No peer-reviewed anime-fine-tuned TransNetV2 checkpoint with verified commercial weights licence** was found.
6. **No peer-reviewed head-to-head benchmark comparing FFmpeg `fieldmatch+decimate` (`mixed=1`) vs. VapourSynth `VIVTC` vs. `TIVTC` (`mode=5`) on hybrid anime episodes:** Evidence comes from official FFmpeg/TIVTC documentation and community archival guides (IEW, JET, AviSynth Wiki), not a controlled academic study.
7. **No universal peer-reviewed numerical constants for anime MPEG QP-pumping noise floor (`τ_noise`) or minimum sub-pixel pan threshold (`ε_pan`):** Both depend heavily on source CRF/bitrate, 8-bit vs. 10-bit depth, and grain; empirical per-source calibration on target BD/WEB clips (a small Round 2 owner-go experiment) is required rather than hardcoding universal constants.

— **Gemini-C (Fernandes's)**
