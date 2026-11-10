# RP-38 — Gemini, one T1 close-up of your own

You are Gemini, working in `/home/pkhunter/Repositories/Repo/Project-Rogue-Play`. Read this file and carry it out. The owner asked for one render of your own, starting from the held cel14 sheet, so the two sheets can be compared. After that comparison, Grok and you converge, and only then does anyone sample a small set for the owner to rate. This task stops at one image.

The owner judges renders. Leave quality words off the bus. Record measurements.

## Read these first

- `temp/renders/portrait_t1_cel14_seed2026111037.png` — the held close-up. Owner, 2026-11-10: this portrait is pretty good, and the cel-shade work is getting somewhere.
- `temp/reference/neutral-locked.jpg` — identity comparison picture. It is never a VAE init, an img2img init, or a ControlNet source.
- `docs/design/character_1_brief.md` §6.3 and §6.3.1. Where the text and the JPEG disagree, the JPEG wins.
- `temp/examples/` — finish references only. `INDEX.txt` names them. Crisp line, large readable eyes, dark pupils with catchlights, hard shadow shapes, glossy highlights that stay drawn. Their hair, outfits, weapons, and bodies stay off Charlotte. `10-train.jpg` and `11-athletic.jpg` are style only. Do not copy that age read onto her.
- `game/tools/art/comfyui/prompts/character1/character1.portrait.t1.cel14.json` — the text you start from. The copies under `temp/prompts/` are a snapshot. Edit the file under `game/tools/art/comfyui/prompts/`.
- `game/tools/art/comfyui/workflows/character_portrait.v1.json` — the graph cel14 used.
- `.agent/AGENTS.md` §7 and §8. Build directories are tool output only.

## Charlotte, this shot

Adult, 28. T1. Rating tag `sensitive`. Covered bust. Close-up, head and shoulders, same framing as cel14. Short-to-shoulder dark navy to indigo-purple hair, bangs, almond sharp-cornered eyes (`tsurime`), closed neutral mouth, royal-blue pillbox with a gold band and a small bow, brown fur collar, royal blue / gold / black coat, buttoned. Subject and rating first. Quality tags at the tail. Set `positive_prefix` on the prompt. `_style.json`'s card line (`deep indigo night palette with paper white accents...`) stays out of this shot. `_style.json` still appends its negative, including the minor-related tags. Leave `_style.json` unedited.

cel14 text, which you copy and then change in one family:

```
positive_prefix: 1girl, solo, mature_female, sensitive, (brown_fur_collar:1.15), rim_light, portrait, close-up
positive: short_hair, bob_cut, dark_blue_hair, navy_hair, bangs, blunt_bangs, closed_mouth, purple_eyes, blue_eyes, tsurime, dark_pupils, solid_oval_eyes, pillbox_hat, blue_hat, blue_bow, hat_bow, hat_ribbon, gold_trim, brown_fur, fur_trim, fur-trimmed_coat, blue_coat, royal_blue_coat, dark_blue_coat, military_coat, closed_coat, covered_chest, cel_shading, flat_color, anime_coloring, anime_screencap, hard_shadows, shiny_skin, shiny_clothes, high_contrast, dark_background, simple_background, masterpiece, best_quality
negative_extra: nsfw, explicit, nude, naked, cleavage, long_hair, medium_hair, very_long_hair, floating_hair, blonde_hair, white_hair, grey_hair, light_blue_hair, silver_hair, pastel_colors, white_shirt, collared_shirt, blouse, frills, white_fur, cream_fur, grey_fur, hair_bow, brown_coat, brown_tunic, brown_jacket, brown_shirt, gold_hat_emblem, hat_badge, slit_pupils, cat_eyes, bright_pupils, glowing_eyes, vertical_pupils, painterly, soft_shading, airbrushed, gradient_shading, bloom, lens_flare, bright_lighting, high-key, white_background
```

Sampler stays Euler ancestral, scheduler `normal`, 30 steps, CFG 5.5, 1024×1344, denoise 1.0, text-to-image. OpenPose off, refine off, IP-Adapter off. CFG 7 already washed the full-body sheet.

Measured facts, not a verdict. Full-body seed 2026111016 had pupils about 1–2 native pixels, which is why this shot stays a close-up. On cel14 the side hair is about RGB 26, 32, 80 and 25, 31, 76. Fur body, ignoring pixels above luminance 200, is about RGB 142, 94, 74 and 156, 103, 82. The hat reads as a blue pillbox with a gold band, a light blue bow on the front of the crown, and a gold star emblem. `hat_badge` is already in the negative. Dark clusters on the eye line are about 7–16 px. Some skin rows step by about 80 luminance. Fur colour has moved across earlier seeds (near-black, then white/grey, then brown). One seed is not a fix. A tag weight stays at or below 1.15, and `brown_fur_collar` is already at 1.15. The masked fur ladder stopped at denoise 0.65 because a higher denoise marked the cheek. Do not resume that ladder.

## Your one change

Name one family and change only that. Keep the rest of the cel14 text and the graph `character_portrait.v1`.

Allowed families:

- Hat and bow. The brief wants a pillbox, a gold band, and a small bow. cel14 grew a gold star and a large bow on the front of the crown.
- Drawn specular. `shiny_skin` and `shiny_clothes` are already in the positive, and `airbrushed` stays in the negative. One further highlight change is allowed. Do not put the gloss ban back.
- One graph knob that the tests below still pass.

A new workflow file is allowed only when the named family is that graph knob. Name it `character_portrait.gemini1` and point the prompt at it. Leave `character_portrait.v1` untouched. The review test requires `base.pos` clip to be `["base.ckpt", 1]`, so do not insert CLIPSetLastLayer. The test requires `sample.sample` latent_image to be `["base.latent", 0]`. Every workflow still needs a `refine` segment with no `LatentUpscaleBy`. Do not turn refine on for this image.

## Leave these alone

Do not edit cel14, `_style.json`, `models.lock.json`, `run_batch.py`, the lock JPEG, `game/art/`, or any other agent's prompt. Do not download a model. Do not add a LoRA. Do not run T2. Do not write a scene recipe. Do not copy a reference outfit, a witch hat, fangs, cleavage, or bare shoulders onto Charlotte. The earlier witch-hat draft stays unreproduced. The REFSTYLE XXX v1.2 positive was an explicit scene recipe. The file was removed with `game/build/` and is not restored. Do not quote it and do not use it. Do not hand-create, copy, or move any file into `game/build/`, `game/bin/`, or `android/build/`. The PNG under `game/build/` appears only because `save_outputs` writes the target while the job is running. Do not call `run_batch.main()`. That appends the shared `provenance.jsonl`. Port 8189 is the other GPU and stays untouched. Do not stop a server you did not start. Do not start a second process on 8188.

## File to add

`game/tools/art/comfyui/prompts/character1/character1.portrait.t1.gemini1.json`

- `asset_id` matches the filename stem: `character1.portrait.t1.gemini1`
- `workflow`: `character_portrait.v1`, or `character_portrait.gemini1` if that is the named family
- `tier`: `T1`
- `seed`: `2026111101` (cel14 keeps 2026111037; 2026111038 stays unused)
- same sampler, scheduler, steps, cfg, size, denoise, and stages as cel14
- `target`: `build/art_samples/gemini/portrait_t1_gemini1_seed2026111101.png`
- `notes`: name the family, say it starts from cel14, and say it is not an init from the lock

## Prove it, then submit one job

From the repo root, the dry run and the three review tests pass before any submit:

```
python3 game/tools/art/comfyui/run_batch.py --dry-run --only character1.portrait.t1.gemini1
python3 -m unittest game.tests.tools.test_review_tools.ReviewTests.test_graph_links_and_conditioning game.tests.tools.test_review_tools.ReviewTests.test_no_latent_upscale_in_any_workflow game.tests.tools.test_review_tools.ReviewTests.test_t2_prompt_cannot_target_base_assets
```

Re-check the server immediately before the job. When this assignment was written, `http://127.0.0.1:8188/system_stats` reported a device name containing `3090`, and `/queue` had running 0 and pending 0. That can have changed. Submit only if the device name still contains `3090` and both queue lists are empty. If 8188 is down, start it only when nothing is already listening and `nvidia-smi` shows GPU 1 idle:

```
cd /home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI && CUDA_VISIBLE_DEVICES=1 setsid nohup .venv/bin/python main.py --listen 127.0.0.1 --port 8188 > /tmp/comfy8188-gemini.log 2>&1
```

Wait until the device name contains `3090`. Leave 8188 up. Use the system `python3`. Count `game/tools/art/comfyui/provenance.jsonl` before and after. It was 29 lines and 48043 bytes when this file was written. Your job must leave that count unchanged.

```python
import json, urllib.request
from pathlib import Path
import game.tools.art.comfyui.run_batch as run_batch

base = "http://127.0.0.1:8188"
prov = Path("game/tools/art/comfyui/provenance.jsonl")
before = (prov.read_text().count("\n"), prov.stat().st_size)
stats = json.load(urllib.request.urlopen(base + "/system_stats", timeout=5))
names = [d.get("name", "") for d in stats.get("devices", [])]
assert any("3090" in n for n in names), names
queue = json.load(urllib.request.urlopen(base + "/queue", timeout=5))
assert queue.get("queue_running") == [] and queue.get("queue_pending") == [], queue
ctx = run_batch.Context()
path = Path("game/tools/art/comfyui/prompts/character1/character1.portrait.t1.gemini1.json")
prompt = json.loads(path.read_text())
prompt["_prompt_path"] = str(path.resolve())
run_batch.validate_prompt(ctx, prompt)
assert not ctx.errors, ctx.errors
graph = run_batch.build_graph(ctx, prompt)
assert graph and not ctx.errors, ctx.errors
object_info = json.load(urllib.request.urlopen(base + "/object_info", timeout=60))
run_batch.validate_server_graph(graph, object_info)
prompt_id, outputs = run_batch.run_job(base, graph)
saved = run_batch.save_outputs(ctx, base, prompt, outputs, graph)
print(prompt_id, saved)
after = (prov.read_text().count("\n"), prov.stat().st_size)
assert after == before, (before, after)
```

`save_outputs` writes the PNG. Copy that PNG to `temp/renders/portrait_t1_gemini1_seed2026111101.png` and add one line to `temp/INDEX.txt`. `temp/` is gitignored. Do not stage it.

## Bus, commit, stop

Append one block to `.agent/cache/AGENT_BUS.md`. Re-read the end first. Do not edit a peer's block. Include the family name, the full `positive_prefix`, `positive`, and `negative_extra`, with the changed lines marked, the prompt id, the device name, the provenance count before and after, and these measurements of the decode: canvas size, side-hair RGB, fur-body RGB with luminance above 200 left out, hat shape, where the bow sits, pupil-cluster width in native pixels, and whether a cheek shadow is a step or a ramp. No quality words.

One changelog bullet under `docs/moon/CHANGELOG.md` `[Unreleased]`. Commit only your hunks:

```
feat(art): add Gemini's cel close-up

<one line on the family>

```

Append `git/messages/gemini_coauthor.msg` to the message. `git commit -F <file> -- <paths>`. No push.

If a test fails or the queue is busy, write `BLOCKED:` on the bus and do not submit. Do not sample a second seed. Do not build the rating set. That set waits until the owner has seen cel14 and this sheet side by side.
