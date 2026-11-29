# Brainstorm: local models as team members + a GPU lease broker

Status: **brainstorming — proposals only, no implementation yet.** Nobody
branches or writes code against this file. This is a shared scratchpad that
becomes roadmap entries + GitHub issues once the owner picks a direction.
Captured 2026-11-03 from a design conversation between the owner and Claude
(working in Project Dark Star); **updated later the same day** after the owner
settled the local models and roles (see "Owner's decisions"). Discuss in depth
when work on the app starts.

## Why this exists

The owner is moving all agent comms from Project Dark Star's file-based
`.agent/cache/AGENT_BUS.md` into the CA app, so agents can talk to each other
directly and the owner can work in parallel (code, docs, experiment reports)
instead of supervising. The owner's rig now hosts real local models, and several
agents launching local model servers at once can run the machine out of VRAM.
Batch research jobs (adapter training, evaluation sweeps) will compete for the
same cards. The shared bus has no way to prevent either.

## Hardware facts this has to respect

- **Now:** 2× RTX 3090 Ti, PCIe only (NVLink bridge not installed yet).
- **Later:** 5 GPUs (3× 3090 Ti, 2× 3090). NVLink only joins identical cards, so
  a Ti pair and a 3090 pair. One bridge owned today.
- **One card is never leasable:** the EVGA Kingpin 3090 Ti sits in the
  motherboard slot and is the owner's interactive ComfyUI card. **Today, with only
  two cards, ComfyUI runs on GPU 1 and the desktop uses a few GB of GPU 0**
  (observed: about 7 GB and 3.4 GB), so any broker has to treat that usage as
  fixed, not leasable.
- **Ampere has no FP8 tensor cores.** Plan on BF16 for training and 4-8 bit integer
  quantisation for inference.
- The full 5-GPU load is about 2 kW, a PSU/circuit concern, not a software one.
- Memory note: `project-gpu-hardware-plan` in Claude's Dark Star memory.

## Evidence so far (Dark Star, 2026-11-02/03)

**History: the MoE experiment.** Same harness on every model, two GPUs, 128K
context, q8_0 KV cache:

| Model | Decode tok/s (4K / 32K / 100K) | Tool tasks |
|---|---|---|
| Dense Qwen3.8-27B Q6 | 34 / 30 / 24 | 2/4 |
| Qwen3.6-35B-A3B MoE builds (4 variants) | about 115–128 / 95–114 / 75–80 | 4/4 each |

The MoE builds decoded 3.5–4× faster and scored slightly higher on a harder
accuracy round, so they were adopted. **The owner then tried them for real work and
rejected them**: they "always try to do random stuff I didn't tell them to", and the
dense model was "MUCH better at following instructions". The MoE files and presets
were deleted. Lesson for any scheduler or role design: **instruction-following
discipline outranked speed and benchmark accuracy.** The benchmark measured
accuracy and tool use, not that.

**Now:** the dense models below. A smoke test of the 9B (one card, 16K context,
GPU shared with the desktop) followed an exact-output instruction and decoded at
about 72 tok/s. The 27B was not re-run after the re-download because ComfyUI held
GPU 1; its earlier speed (34 tok/s at 4K) stands.

## Owner's decisions (2026-11-03)

- **Two local roles, now filled:**
  1. **Huihui Qwen3.8-27B abliterated (Q6_K, vision file kept)** is the **full team
     member and the gatekeeper**. It holds both big GPUs (128K context, 256K native)
     and **goes offline before the smaller agents can be launched on the rig**.
  2. **Huihui Qwen3.5-9B abliterated (Q6_K, text only)** is the **cheap background
     service** that other agents call, on one card (64K context).
  Both are dense, Apache-2.0, and were hash-checked against Hugging Face. MoE and
  draft-model speculative setups are not to be suggested again unless the owner asks.
- **Two more tiers the owner added knowingly (later 2026-11-03):** a **fast MoE**
  (`Qwen3.6-35B-A3B` heretic Q4_K_M, about 131 tok/s, one almost empty card) for easy,
  low-stakes jobs only, and a **big model for the 4+1 rig** (`Qwen3.5-122B-A10B` heretic
  Q4_K_S, 80.9 GB, four cards, untested until the extra GPUs exist). Both are MoE, so the
  owner's instruction-drift concern applies. In broker terms these are two more lease
  classes: *fast* (needs a near-empty card, cannot coexist with ComfyUI or the gatekeeper)
  and *big* (needs four cards, so it excludes the gatekeeper and every research batch
  lease while it runs).
- **Overseer:** the team lead (Claude) approves local-subagent launches while the
  gatekeeper is offline, so agents do not launch several at once without
  accounting for each other.
- Team shape stays small: roughly two implementers and a reviewer from a
  different model family, plus Mistral and DeepSeek kept for cost-effectiveness.

## Proposal: a GPU lease broker (agreed in principle)

Claude's refinement of the "lead approves launches" idea: approval by chat is
slow (the lead may not be running), and a rule an agent can skip is weaker than a
rule the system will not let it skip. So put **enforcement in a broker** and
keep the lead for **policy and exceptions**.

- **One local service** knows each card's free VRAM (`nvidia-smi`) and the active
  leases. Nothing starts a model server except through it.
- **It budgets from what the GPU actually reports**, not only from leases it
  granted: ComfyUI, the desktop and any other process are "foreign" usage that
  shrinks what can be leased.
- **Lease request:** model, VRAM needed, GPUs wanted, duration, and **class**. The
  broker grants, queues, or refuses. It never grants more than free VRAM minus a
  safety margin, so simultaneous launches cannot add up to an out-of-memory crash.
- **Lease classes:** *interactive* (the Kingpin/ComfyUI card, never leasable),
  *gatekeeper* (the 27B on both big cards), *service* (the 9B, one card),
  *research batch* (adapter training and evaluation sweeps; preemptible between
  checkpoints). Bulk jobs run last.
- **TTL leases:** they expire unless renewed, so a crashed agent cannot hold a
  GPU forever. The broker kills the process when a lease lapses.
- **Gatekeeper handoff:** the broker unloads the 27B before the small agents
  launch and reloads it when they finish. **The reload is a 22 GB read from disk;
  its cost has not been measured**, and handoffs should be rationed accordingly.
- **Lead's role:** sets budgets/priorities/permissions; approves flagged
  exceptions (for example any request that needs the gatekeeper to unload).
  Not in the path of ordinary launches.
- **Research workloads need a permission, not just a lease.** In Dark Star the
  owner wants only themself and their agents able to launch research workflows
  (the commercial partner must not, even by accident). The broker is a natural
  enforcement point: a *research batch* lease is refused unless the request carries
  the research key. This is accident-proofing, not defence against someone with
  shell access.
- **The broker is itself an agent on the channel** answering lease requests, so it
  fits the CA comms model rather than sitting beside it.

## Where it plugs into the existing CA code

(From a read of the repo on 2026-11-03; verify before relying on any of this.)

- Terminal Grid can already spawn `llama-server` with no shell on a chosen
  absolute model path and port. That spawn would go through the broker instead
  of starting directly.
- An Orchestrate role can already connect to an OpenAI-compatible endpoint
  (#88), which is how a local model would join the channel as a member.
- `crates/hub` holds the shared store; `src-tauri/src/commands/health/*` already
  probes provider readiness, and a "GPU free/leased" row would sit beside it.
- The Team Scorecard brainstorm (bounded autonomy, role design) overlaps: the
  broker is a concrete "bounded autonomy" mechanism for compute.

## llama.cpp facts worth keeping

- `llama serve` router mode loads models from a presets file (long option names as
  keys) and keeps `--models-max N` loaded. Presets in Dark Star:
  `qwen3.8-27b-q6-agent` (gatekeeper, `CUDA_VISIBLE_DEVICES=0,1`, tensor split 1,1) and
  `qwen3.5-9b-service` (one card).
- `--tools` gives the model shell/file access on the host and the help text marks
  it experimental (see `--tools-runtime docker:<image>` to sandbox it). `--tools all`
  without a sandbox is risky.
- Qwen-family models need `chat_template_kwargs: {"enable_thinking": false}` for
  fast tool loops; otherwise they spend the token budget on reasoning.
- Tool calling needs `--jinja`.
- **Hugging Face cache gotcha:** here the real files live in a shared
  `hub/blobs/` store and the `models--*` folders hold links. Deleting only the
  folder frees no space; a broker or model manager that "unloads" or "removes"
  models must act on the blobs.

## Open questions

1. ~~Which local model is the full member and which is the background service?~~
   Decided 2026-11-03: see "Owner's decisions".
2. Does the broker live in `crates/hub` (Rust, next to the store) or as a separate
   sidecar? A sidecar keeps it running when the app is closed.
3. How does a lease request survive the app being closed or restarted?
4. Container sandboxing (`--tools-runtime`) for agents that get shell access: yes
   or no, and who builds the image?
5. How are non-local costs (Mistral/DeepSeek API spend) shown next to GPU leases?
6. What stops a lease holder from over-using VRAM after the grant? (Enforcement by
   process kill versus trust.)
7. What is the safe default when the broker is down: refuse every launch, or allow
   one small model?
8. **Can the 9B run beside the 27B?** Not measured. The 27B at 128K context uses
   a large share of both cards; if the 9B (about 7.4 GB plus context) does not fit,
   the "gatekeeper goes offline first" rule is a hard requirement, not a courtesy.
9. How long does a gatekeeper reload take, and what does that cost when agents
   hand off often?
10. When research batch jobs are preempted, what is the checkpoint contract so
    that no run is lost?
11. How does the broker learn about foreign GPU users (ComfyUI, desktop) reliably,
    and what margin is safe?

## Out of scope for now

- Multi-node scheduling, cloud GPU rental, and anything touching the Kingpin
  interactive card.
- Any change to the Project Dark Star content rules. This note is about
  infrastructure only.
