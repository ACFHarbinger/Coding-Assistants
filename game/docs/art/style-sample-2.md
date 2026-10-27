# Style sample 2

Review samples for the no-LoRA look after the pixel-space refine fix (#65). These PNGs are not shipping assets. They are not listed in `game/data/assets/manifest.json`, and the placeholder files under `game/assets/` were restored after each job. The files are gitignored copies under `game/build/art_samples/style-sample-2/`.

`run_batch.py` was run with the existing prompt files and `--models-root` pointed at the Hyperion model store. The LoRA stage was left off. Prompts, workflows, and `models.lock.json` were not edited.

Seeds are the `seed` field of each prompt file. Image sha256 values were computed on the copied PNGs. The model line is the checkpoint entry in `game/tools/art/comfyui/models.lock.json` (not a newly hashed weight):

`checkpoints/Illustrious-XL-v2.0.safetensors` sha256 `c2a1a3eaa13d4c107dc7e00c3fe830cab427aa026362740ea094745b3422a331`

| File | Asset id | Seed | sha256 |
| --- | --- | --- | --- |
| `strike.png` | `card.strike.art` | 3232084594 | `2177455275f57d657433b3501b6b49b70f8c07428f0f0274a7c02537184cce3f` |
| `tempt.png` | `card.tempt.art` | 85671269 | `64739bf47ab2b91d05b3620f92d08f17c93fe4bdf217ad3f155af812f20e90b0` |
| `e1_sparring_partner.png` | `enemy.e1_sparring_partner.character` | 704478912 | `aec1ce258540e8b1375278602ff34a791821310a78c6eb1cc19e72381728e042` |
| `e1_sparring_partner_sprite.png` | `enemy.e1_sparring_partner.sprite` | 286328290 | `7c777de0ca579b8b4bb96893cdccad55cbd49827a9d972dd0df0e3de0f9771c3` |
