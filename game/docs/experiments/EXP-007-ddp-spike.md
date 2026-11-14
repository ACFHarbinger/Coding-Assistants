# EXP-007: DDP Spike Record Template

**Purpose:** Record the results of a Distributed Data Parallel (DDP) spike run on the pinned `sd-scripts` commit to verify multi-GPU training works correctly before the Training screen gains a start button.

**Owner:** _To be filled by the owner when they run the spike._

**Date:** _YYYY-MM-DD_

---

## 1. Configuration

| Field | Value | Source |
| --- | --- | --- |
| sd-scripts commit | _From `game/tools/art/lora_training/sd_scripts.lock.json`_ | lock file |
| Checkpoint | _From `pipeline/configs/models.yaml` primary_ | models.yaml |
| Number of GPUs | _2 (MVP default)_ | --gpus N |
| Accelerate command | _Full command from train_lora.sh --dry-run_ | script |

---

## 2. Hardware

| Field | Value |
| --- | --- |
| GPU 0 UUID | _From nvidia-smi_ |
| GPU 0 Model | _From nvidia-smi_ |
| GPU 0 VRAM | _24 GB (RTX 3090 Ti or RTX 3090)_ |
| GPU 1 UUID | _From nvidia-smi_ |
| GPU 1 Model | _From nvidia-smi_ |
| GPU 1 VRAM | _24 GB (RTX 3090 Ti or RTX 3090)_ |
| CUDA_VISIBLE_DEVICES | _From lease pool_ |

---

## 3. DDP Verification

### 3.1 Process Launch

- [ ] Command included `accelerate launch --multi_gpu --num_processes 2`
- [ ] Two Python processes visible via `ps aux | grep sdxl_train_network.py`
- [ ] No fallback to single-GPU mode (verify process count == 2)

### 3.2 Training Phases

| Phase | GPU 0 Observed | GPU 1 Observed | Notes |
| --- | --- | --- | --- |
| Initialization | | | |
| Cache writing | | | One rank writes latents/text-encoder outputs to disk |
| Rank 0 reader | | | Reading from cache |
| Rank 1 reader | | | Reading from cache |
| First step | | | |
| Loss reported | | | |

### 3.3 Log Snippets

Add relevant log lines below, with timestamps and GPU rank if applicable.

```
[rank0] ...
[rank1] ...
```

---

## 4. Metrics (from metrics.py)

Run `metrics.py` on the training log to extract structured metrics.

| Step | Key | Value | GPU ID | Timestamp |
| --- | --- | --- | --- | --- |
| | | | | |

**Metrics file:** _Path to JSONL output from metrics.parse_file()_

---

## 5. Per-Rank Configuration

| Field | Value | Computed |
| --- | --- | --- |
| Per-rank batch size | _From accelerate launch_ | Per-rank batch |
| Gradient accumulation | _From script_ | Gradient accumulation |
| Process count | _2_ | Process count |
| Effective batch | _From script output_ | per_rank_batch × gradient_accumulation × process_count |
| Learning rate | _From script_ | Learning rate |

---

## 6. Results

| Metric | Value | Expected | Pass/Fail |
| --- | --- | --- | --- |
| Two ranks launched | Yes/No | Yes | |
| Cache writing observed | Yes/No | Yes | |
| Both ranks reading cache | Yes/No | Yes | |
| First step completed | Yes/No | Yes | |
| Loss values reasonable | Yes/No | Yes (e.g., < 10.0) | |
| No GPU OOM | Yes/No | Yes | |
| Memory usage per GPU | _MiB_ | < 24000 | |

---

## 7. Issues

List any issues encountered during the spike:

- _None_ or describe issues

---

## 8. Owner Notes

_Free-form notes from the owner's run._

---

## 9. Follow-up Actions

- [ ] Update `train_lora.sh` if any issues found
- [ ] Update `run_record.py` dataclass if interface needs adjustment
- [ ] Update `metrics.py` parsers if log format differs from expected
- [ ] Update Training screen to enable start button

---

**Template version:** 1.0 (RP-14E, 2026-11-14)
