# Audio tools and connectors shortlist

**Status:** research only. Nothing in this file is approved to download, install or purchase.\
**Date:** 2026-11-24 (Europe/Lisbon). Links were checked the same day (GET, HTTP 200 unless noted).\
**Scope:** tools that game developers, professionals and hobbyists use for voice, sound effects and game audio, plus how agents can drive them the same way they already drive Krita, Blender, Inkscape and OpenToonz. Models are covered only where a front-end or connector is part of the tool story. The existing voice-model shortlist in `docs/planning/pipeline-roadmap-proposal.md` §4 still stands.

This is a recommendation, not a lock. No tool is installed until the owner says so.

---

## 1. What is already in the repo

The game is **Godot 4.7.2** (`docs/design/technical_design_document.md`). Presentation, including audio, lives in `game/`.

`docs/design/audio_design_document.md` already sets the shipped formats and buses:

- Music and ambience: `.ogg`
- Low-latency SFX: `.wav`
- Buses: `Master`, `Music`, `SFX`, `UI`
- Card SFX should use slight pitch randomisation (±5%)
- Soundtrack and SFX stay SFW, including promotional material

Draft combat barks already exist in `docs/design/boss_voice_lines.md` (changeable; not recorded). A voice-model evaluation (Drama-3-Japanese for private research only, Apache/MIT alternatives for anything that might ship) is Phase G of `docs/planning/pipeline-roadmap-proposal.md`. The voice and SFX *pipeline* has not been built yet.

On the owner's Linux machine (Linux-MSI-Carbon), the only audio-adjacent tool already present is **FFmpeg** on `PATH` (`/usr/bin/ffmpeg`). PipeWire (`pw-cli`) is there as the system sound server. There is no REAPER, Ardour, Audacity, LMMS, Surge, Piper or similar under `~/Downloads/Apps`, and the only Flatpak app is OpenToonz. Art tools already follow the pattern in `AGENTS.md` §6 and `.agent/tools/find-tool.sh`.

---

## 2. Copy the existing art and video connector pattern

Agents already drive creative tools in a fixed way. Audio should copy that, not invent a second system.

| Piece | Art / video today | Audio equivalent |
| --- | --- | --- |
| Resolve the binary | `.agent/tools/find-tool.sh` globs `~/Downloads/Apps` or uses `PATH` / Flatpak. Never hard-code a version. | Add cases for `ardour`, `audacity`, `reaper`, `piper`, etc. when a tool is actually installed. |
| Verified recipes | `.agent/skills/<tool>/SKILL.md` (Krita, Blender, Inkscape, OpenToonz, ffmpeg/ogv). Commands were run on this PC. | One skill per audio tool, written only after a trial on this PC. |
| Rules | `.agent/rules/art-tools.md`: headless first, don't leave a process running, sources vs outputs, provenance, GPU lock, honest reporting. | A sibling `.agent/rules/audio-tools.md`, plus a GPU lock whenever a voice model would occupy a card. |
| Headless vs GUI | Blender `-b`, Inkscape CLI, Krita `--export`, OpenToonz `tcomposer`. Open a GUI only when the owner asked to see it. | FFmpeg and `sfxr-to-wav` stay CLI. DAWs and Audacity are GUI apps. |
| MCP while the app is running | Krita has no `--script` flag. Agents use the `krita_*` MCP tools after `krita_health`. If it fails, tell the owner to start Krita; never launch a second instance. | Same for Ardour's official MCP HTTP surface, and for any Audacity/REAPER bridge: health-check the endpoint, don't start a second copy. |
| Sources vs shipped files | `.blend` / `.kra` / `.svg` / `.tnz` live beside the asset under `game/art/`; renders go under `temp/renders/`. The game only gets PNG/JPG, `.ogv`, `.glb`. | Editable sessions (`.ardour`, `.rpp`, `.aup4`, jsfxr JSON) stay as sources. The game only gets `.wav` (SFX) and `.ogg` (music, VO, ambience), matching the audio design doc. Scratch files go under `temp/`. |
| Provenance | `game/art/ai-register.csv` or a licence note. Unknown licence = not shippable. | Same rule for every downloaded sample, generated clip and voice take. A small audio register (or an extension of the existing one) should name the tool, version, licence and prompt or session. |
| Owner gates | Downloads, installs and purchases need an explicit go. The owner judges the work by eye. | Same, and the owner judges audio by ear. |

A first audio trial, when one is approved, should look like `docs/planning/handmade-tools-trial-krita.md`: set up the connector, try two or three small tasks, write down what the MCP or CLI can and cannot do, then fill in the skill.

---

## 3. Recommended starter stack

Six pieces. The first two are already on the machine. The other four need an owner go before any download.

| # | Tool | Role | Linux | Cost / licence | Agent connector | Why it is in the stack |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | **FFmpeg** (already at `/usr/bin/ffmpeg`) | Convert, trim, fade, loudness (`loudnorm`), resample, and encode the game's `.wav` / `.ogg` | Yes, already installed | LGPL/GPL, system package | No new MCP needed. Wrap it as `.agent/skills/ffmpeg-audio/SKILL.md`. `find-tool.sh` already has an `ffmpeg` case. | Instant win. This is the Inkscape/ffmpeg of the audio stack: headless, scriptable, no install. |
| 2 | **Godot 4.7.2 native audio** (already the engine) | Buses, playback, pooling, pitch randomisation, later interactive music | Yes | MIT (Godot) | No middleware required for v1. A short `.agent/skills/godot-audio/SKILL.md` plus the official docs. `find-tool.sh godot` already resolves the editor. | The audio design doc already assumes Godot buses. Godot 4.3+ also has `AudioStreamSynchronized`, `AudioStreamInteractive` and `AudioStreamRandomizer`, which cover a card-game's needs (UI clicks, combat hits, music beds, allure stings) without FMOD or Wwise. |
| 3 | **jsfxr** (and optionally **bfxr-mcp**) | Procedural game SFX: card flicks, UI blips, hits, pickups, whooshes | Yes (browser, or `sfxr-to-wav` CLI). ChipTone has no official Linux build. | jsfxr is a JS port of sfxr (open source). ChipTone exports are [CC0](https://sfbgames.itch.io/chiptone). | **CLI today:** `sfxr-to-wav` from [chr15m/jsfxr](https://github.com/chr15m/jsfxr). **MCP, newer and small:** [zaynabed/bfxr-mcp](https://github.com/zaynabed/bfxr-mcp) (preset + mutate + permalink, writes WAV). Optional in-editor plugin: [tomeyro/godot-sfxr](https://github.com/tomeyro/godot-sfxr). | This is the fastest path to the tactile card and combat SFX the design doc asks for. Agents can batch-generate variations; the owner picks by ear. |
| 4 | **Ardour 9.5+** | DAW: layer SFX, build stings, mix VO, host Surge XT | Yes. Official ready-to-run builds, or Flathub `org.ardour.Ardour` **9.10.0** (community package, not verified by Ardour Developers, checked 2026-11-24). | GPLv2+ source. Official pre-built binaries are pay-what-you-want from the [download page](https://ardour.org/download.html) (the project asks for payment for the convenience of a ready-to-run build; building from source is free and unsupported). | **Official experimental MCP HTTP** since 9.5 (2026-05-19): enable *MCPHttp* under Preferences → Control Surfaces. Default `http://127.0.0.1:4820/mcp`. Tools cover session, transport, tracks, plugins, markers, regions and MIDI JSON. Docs: [Using the MCP HTTP Surface](https://manual.ardour.org/using-control-surfaces/mcp-http/). This is the closest match to the Krita MCP pattern, and it is first-party. | Best free-as-in-speech DAW that already speaks MCP on Linux. Use it the way Krita is used: the owner (or an agent, after a health check) starts one instance; agents then edit the live session. |
| 5 | **Audacity 4** (for Afonso) | Learn recording, cleaning, fades, loops and export | Yes (official Linux builds) | GPL | **Not agent-ready in 4.0.** The [4.0.0 notes](https://www.audacityteam.org/changelog/4.0.0/) (2026-09-03) list Macro Manager and the scripting pipe as unavailable, with restoration planned. Community MCP servers ([xDarkzx/Audacity-MCP](https://github.com/xDarkzx/Audacity-MCP), [vecnode/dawmcp](https://github.com/vecnode/dawmcp) `--daw=audacity`) need `mod-script-pipe` and target **3.x**. A Linux test of 4.0.1 found no pipe strings in the binary ([Hatada, 2026-10-11](https://tech.hatada.jp/en/posts/audacity-4-scripting-not-available-yet-en)). | The best free editor course for game SFX is written for Audacity 4 (see the learning path). Afonso should learn here. Agents should edit with FFmpeg and Ardour until the pipe (or an official MCP) returns. If agents must drive Audacity sooner, that is an owner decision: keep a 3.4.x apt build just for scripting, or look at [Tenacity](https://tenacityaudio.org/) (the fork that still documents pipe scripting). Do not assume Tenacity is a drop-in for dawmcp until it is tested here. |
| 6 | **A local TTS front-end** (placeholder first) | Pre-render voice lines from the draft bark tables | Yes | Depends on the engine (see below) | Several MCP servers already exist and can write WAV/OGG to disk. | Lets agents produce scratch reads of the existing line lists so Afonso can judge tone, timing and lip-flap needs. Character-voice quality is a later listen test, not a day-one install of every model. |

**Recommended first plugin inside Ardour (not a seventh app):** [Surge XT](https://surge-synthesizer.github.io/) (GPL-3.0), a serious open-source synth that runs as LV2/VST3/CLAP on Linux. It is the right tool for allure-threshold chimes and elite stings. Flathub even offers it as an add-on next to the Ardour package. [muser](https://github.com/claw-works/muser) claims an MCP/CLI that can drive Surge XT and Vital; it looks early, so treat it as a probe after Ardour itself works, not as a reason to install Vital.

**Placeholder voice engines to try first** (permissive, small, already in the pipeline roadmap):

- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) — Apache-2.0, tiny, CPU-capable, preset voices, no cloning. Good for placeholder VO.
- [Piper](https://github.com/OHF-Voice/piper1-gpl) — engine is GPL-3.0-or-later; each voice has its own model card. MCP: [nizovtsevnv/piper-mcp-server](https://github.com/nizovtsevnv/piper-mcp-server), and [HappyMonkeyAI/speech-lab-mcp](https://github.com/HappyMonkeyAI/speech-lab-mcp) (Piper + Pocket TTS, writes WAV paths).

**Character / anime-style voice, later, after a listen test:**

- [VOICEVOX](https://voicevox.hiroshiba.jp/term/) — Japanese character TTS. The *software* may be used commercially with credit; **each voice library has its own terms**, and some exclude games. MCP: [yataro-fujinaga/mcp-tts](https://github.com/yataro-fujinaga/mcp-tts) (VOICEVOX + Style-BERT-VITS2).
- [Style-BERT-VITS2](https://github.com/litagin02/Style-Bert-VITS2) — high-quality style-controlled TTS, popular for character work. **Software is AGPL-3.0**, which matters if the *program* were ever bundled. Pre-rendered lines are a different fact pattern, but counsel should still look at it before a ship decision.
- GPT-SoVITS — cloning from a short reference, multilingual (including Japanese). MCP: [Ccccr231/gpt-soviuts-mcp](https://github.com/Ccccr231/gpt-soviuts-mcp) talks to a local `api_v2.py`.
- Drama-3-Japanese remains **private research only**, as already written in the pipeline roadmap. Do not bundle those weights.
- Qwen3-TTS, Fun-CosyVoice 3 and the other Apache-2.0 options in the roadmap stay the shipping-leaning model shortlist.
- [Applio](https://github.com/IAHispano/Applio) (MIT) is the current RVC-style conversion GUI on Linux. Useful later for turning a consented or synthetic take into a character timbre. Never clone a real voice actor without consent, whatever the tool licence says.

Voice jobs that need a GPU must take the same GPU lock the clip runner uses, and should prefer GPU 1 while ComfyUI holds GPU 0.

---

## 4. How agents would plug in

Once the owner approves installs, the wiring is:

1. **FFmpeg skill (no install).** Recipes for: WAV/OGG encode, `loudnorm` or peak-normalise, trim and fade, resample, and a one-line "make this file game-ready" command. Report command, exit code, duration and peak the way art-tools.md already requires.
2. **Godot audio skill (no install).** How to place files, how the Import dock should treat WAV vs OGG ([importing audio samples, Godot 4.7](https://docs.godotengine.org/en/4.7/tutorials/assets_pipeline/importing_audio_samples.html)), how to set the `Master` / `Music` / `SFX` / `UI` buses, and how to use `AudioStreamRandomizer` for the ±5% pitch rule.
3. **jsfxr CLI and/or bfxr-mcp.** Agent generates 3–5 variations with a seed, writes WAV into a scratch folder, and asks the owner to pick. Keep the jsfxr JSON or Bfxr permalink as the source, the same way a `.kra` sits beside a PNG.
4. **Ardour MCP, Krita-style.** Start one Ardour session (owner, or an agent after asking). Check `http://127.0.0.1:4820/mcp` first. Bind the MCP client to that HTTP endpoint (the Ardour manual already shows Codex, Gemini, Claude Desktop via `mcp-remote`, and Copilot). Agents list tracks, add a plugin, drop regions, export; they do not launch a second Ardour. Keep official MCP listening on localhost only.
5. **Audacity** stays a human learning tool in 4.0. Agents use FFmpeg for the same trims and fades until scripting comes back.
6. **TTS MCP.** `list_voices` then `synthesize`, write a WAV, run it through the FFmpeg skill, drop it on a test scene. Character engines get their own skill after the listen test, with licence notes in the register.

This is deliberately the Krita / OpenToonz split: CLI where a CLI exists, and a live-app MCP where the useful work happens inside a GUI.

---

## 5. Survey by category (what was considered)

### 5.1 DAWs

| Tool | Linux | Cost / licence | Connector | Verdict |
| --- | --- | --- | --- | --- |
| **Ardour 9.5+** | Yes | GPLv2+; official builds pay-what-you-want | Official experimental MCP HTTP (mature enough to document, still marked experimental) | **Starter DAW.** |
| **REAPER** | Yes, [official Linux x86_64 build](https://www.reaper.fm/download.php) | 60-day full evaluation. Discounted licence **USD 60** for personal use, or commercial use with yearly gross revenue under USD 20,000; otherwise USD 225. One key, one machine at a time. Free upgrades through 8.99. [Purchase](https://www.reaper.fm/purchase.php). | Strongest *third-party* MCP: [vecnode/dawmcp](https://github.com/vecnode/dawmcp) `--daw=reaper` (Rust, file-IPC to a Lua bridge, no extra extension). Also first-class ReaScript (Lua/EEL/Python). | **Best paid alternative** if the official Ardour MCP feels early, or if Afonso wants the larger tutorial library. Evaluate during the 60 days before paying. |
| **Bitwig Studio** | Yes | Paid (not indie-cheap) | [sorinirimies/bitwig-mcp-rs](https://github.com/sorinirimies/bitwig-mcp-rs) exists (recent, small). | Capable Linux DAW, poor fit on price for a first stack. |
| **LMMS** | Yes | GPLv2 | No serious MCP found. | Fine hobby DAW, weak agent story. Skip for now. |
| **Maru** | Claims adapters for several DAWs | Commercial service | [maru.audio/mcp](https://maru.audio/mcp) is still experimental as of late 2026, with native DAW checks pending. | Not a starter tool. Revisit only if first-party Ardour/REAPER connectors disappoint. |

### 5.2 Audio editors

| Tool | Linux | Cost / licence | Connector | Verdict |
| --- | --- | --- | --- | --- |
| **Audacity 4.0** | Yes | GPL | Pipe and macros not in 4.0 | **Learn on it.** Don't plan agent work against 4.0 yet. |
| **Audacity 3.4.x / 3.7.x** | Yes (apt 3.4.2 was confirmed to spawn pipes on Ubuntu; a 3.7.9 AppImage did not, in one published test) | GPL | `mod-script-pipe`; [xDarkzx/Audacity-MCP](https://github.com/xDarkzx/Audacity-MCP) (community, ~150 stars, 3.x only); dawmcp `--daw=audacity` | Only if we deliberately keep a 3.x build for agents. |
| **Tenacity** | Yes (AppImage) | GPL, Audacity fork | Documents pipe scripting | Worth a look if we want a 3.x-style editor without Muse Group Audacity 4. Untested here. |
| **ocenaudio** | Yes | Freeware (not open source) | No useful scripting/MCP found | Nice UI, poor agent fit. Skip. |

### 5.3 SFX design and synthesis

| Tool | Linux | Cost / licence | Connector | Verdict |
| --- | --- | --- | --- | --- |
| **jsfxr / sfxr.me** | Yes | Open source (jsfxr); in-browser | `sfxr-to-wav` CLI | **Starter SFX generator.** |
| **Bfxr / bfxr-mcp** | Yes (Node, no browser required for the MCP) | MIT synth core (vendored from increpare/bfxr2) | Dedicated MCP | Optional companion. Early project; test before depending on it. |
| **ChipTone** | HTML5 (Win/Mac downloads only) | Free tool; sounds CC0 | No official CLI/MCP | Use in a browser if wanted. Not a first Linux install. |
| **Surge XT** | Yes | GPL-3.0 | Hosted inside Ardour/REAPER. muser MCP is an early option. | **Starter synth, as a plugin.** |
| **Vital** | Linux build exists | Free version is proprietary; Vitalium is the FOSS fork | muser claims support | Skip until Surge XT is not enough. |
| **Pure Data / PlugData** | Yes | Pd is BSD-ish; PlugData *builds* are AGPL-3.0 because of JUCE | Pd is inherently scriptable; no first-class MCP found | Excellent later for procedural/generative SFX. Not day one. |
| **Carla** | Yes | GPL-2.0-or-later | Plugin host, not a DAW | Only needed if plugin hosting outside Ardour becomes painful. |

### 5.4 Game audio middleware (engine fit)

The engine is Godot 4.7.2. Recommendation: **stay native for v1.** Revisit middleware only if interactive music, states and live mixing outgrow Godot's own `AudioStreamInteractive` / buses.

| Tool | Linux authoring | Godot runtime | Licence notes | Verdict |
| --- | --- | --- | --- | --- |
| **Godot native** | Yes (the editor) | Built in | MIT | **Starter.** Docs: [audio buses](https://docs.godotengine.org/en/4.7/tutorials/audio/audio_buses.html), [audio streams](https://docs.godotengine.org/en/4.7/tutorials/audio/audio_streams.html), [AudioStreamRandomizer](https://docs.godotengine.org/en/4.7/classes/class_audiostreamrandomizer.html), [AudioStreamInteractive](https://docs.godotengine.org/en/4.7/classes/class_audiostreaminteractive.html). |
| **FMOD Studio** | **Yes**, native Linux since 2.02, still current in the 2.03/2.04 line | Community [utopia-rise/fmod-gdextension](https://github.com/utopia-rise/fmod-gdextension) (Godot 4.6+, FMOD 2.04; Linux libs included). Firelight is not an official Godot integration, but points at this one. | [Free Indie](https://www.fmod.com/licensing) if developer yearly revenue is under USD 200,000 **and** the game's development budget is under USD 600,000; otherwise paid tiers. FMOD logo required unless a waiver is bought. Must register the project. Authoring itself is not separately licensed. | Best middleware *if* we outgrow native. Linux-authorable, which Wwise is not. |
| **Wwise** | **No.** The [Audiokinetic download page](https://www.audiokinetic.com/download/) still says Linux is unsupported for the authoring client. The SDK has Linux runtime libs, and [alessandrofama/wwise-godot-integration](https://github.com/alessandrofama/wwise-godot-integration) is an active Godot 4.3+ GDExtension (releases include 2025.1 and 2026.1). | Runtime can target Linux; authoring would need Windows/macOS or a VM. | Audiokinetic has a free indie licence (confirm current caps on their pricing page before any commitment). | Poor fit while this machine is the only workstation. Do not plan on it. |

### 5.5 Asset and library managers

There is no need for a commercial library manager at the start. Use a repo folder plus a provenance register, the way art already works.

| Source | Commercial use | Automation | Notes |
| --- | --- | --- | --- |
| **Project folder + CSV register** | N/A | Agents can already write this | **Starter.** |
| **[Kenney](https://kenney.nl/support)** | Yes, CC0, attribution optional | Manual download (owner go first) | Good placeholder UI and impact packs. |
| **Freesound** | *Each sound* has its own CC licence; some are CC BY-NC. The [Freesound API terms](https://freesound.org/docs/api/terms_of_use.html) allow the free API **only for non-commercial use**. Commercial API access needs a deal with Freesound. | Do **not** stand up a Freesound MCP for this commercial game without that deal. Manual, per-sound licence checks only. | Useful as a human browse, not as an agent firehose. |
| **[BBC Sound Effects / RemArc](https://sound-effects.bbcrewind.co.uk/licensing)** | **No**, not without permission. The published terms allow non-commercial personal or research use, and formal education. Commercial use is licensed through Pro Sound Effects. | Research / ear-training only. | Do not put these in the game. |

---

## 6. Learning path for Afonso

Short, single-deliverable milestones. Most are 45–90 minutes. Stop at the end of each one and listen back; do not chain three lessons in a sitting unless it still feels easy. All of these are free. Nothing below requires a purchase. Items that need a new install wait on an owner go.

### Already possible (no new software)

**M0 — Hear the engine (45 min).** Read `docs/design/audio_design_document.md`. Then follow the Godot 4.7 [audio buses](https://docs.godotengine.org/en/4.7/tutorials/audio/audio_buses.html) page and create `Master`, `Music`, `SFX`, `UI`. Import one existing click or a one-second FFmpeg-generated tone as `.wav`, hook it to a UI button, and play it.

**M1 — Playback and variation (60 min).** Official Godot tutorial, [Finishing up](https://docs.godotengine.org/en/4.7/getting_started/first_2d_game/07.finishing-up.html) (the sound section). Then add an [AudioStreamRandomizer](https://docs.godotengine.org/en/4.7/classes/class_audiostreamrandomizer.html) with about ±5% pitch, as the design doc specifies. Deliverable: one button that never sounds identical twice.

### After jsfxr is approved

**M2 — Ten game SFX from a synth (45–60 min).** Use [sfxr.me](https://sfxr.me/) (or the CLI once installed). Make roughly ten sounds that map to the design doc: shuffle, slide, draw, stance flip, card play, hit, block, energy pulse, allure chime (a rough stand-in is fine), UI click. Export WAV, name them consistently, write a one-line licence note (original jsfxr output). Deliverable: a tiny kit the game can import.

### After Audacity 4 is approved

**M3 — The 12-lesson game-SFX course (45–90 min each, 12 sessions).** [Make Your Own Game Sounds](https://playermotion.games/lessons/ztgc-03-make-your-own-sounds) (Player Motion, free, written for Audacity 4.0). Numbered click-by-click steps, a printable workbook, and a 30-sound kit at the end: footsteps, impacts, UI, whooshes, a seamless ambience loop, plus export and source notes. Do **one lesson per session**. This is the backbone of the learning path.

### After Ardour (or REAPER) is approved

**M4 — Layer two sounds (2 × 60–90 min).** Session A: layer a card-play (paper transient + a soft tail). Session B: layer a combat hit (transient + body + a short verb). Export WAV, run it through FFmpeg if needed, import into Godot. This is also the first Ardour MCP trial for agents, documented like the Krita handmade trial.

**M5 — One musical sting in Surge XT (60–90 min).** Host Surge XT in Ardour. Make one allure-threshold chime and one elite-encounter sting. Keep them short and SFW. Deliverable: two looping or one-shot OGGs on the Music or SFX bus, as appropriate.

### Interactive music, still in Godot

**M6 — Crossfade two beds (60–90 min).** [One-Stop Shop to Interactive Music in Godot, Part 1: AudioStreamSynchronized](https://thegodotbarn.com/contributions/tutorial/116/one-stop-shop-to-interactive-music-in-godot-part-1-audiostreamsynchronized) (free, Godot 4.3+, CC BY). Deliverable: a deckbuilding bed that can swell into a battle layer without a hard cut. Part 2 of that series covers `AudioStreamInteractive` when this one feels comfortable.

### Voice, after a TTS front-end is approved

**M7 — Placeholder VO (60–90 min).** Pick five draft lines from `docs/design/boss_voice_lines.md` (for example Thalassa's decided line plus four intros). Synthesise them with Kokoro or Piper, trim and loudness-match in Audacity or FFmpeg, drop them on a test scene. Deliverable: a short listen pass, not a lock.

**M8 — Character-voice bake-off (several short listen sessions, not one long one).** A/B a shippable-licence engine (Kokoro, and later Qwen3-TTS or CosyVoice if those installs are approved) against one anime-leaning front-end (VOICEVOX and/or Style-BERT-VITS2 / GPT-SoVITS) and, for private research only, Drama-3-Japanese. Write down which takes feel like the character. No shipping decision and no weight committed to the game until that listen, matching pipeline Phase G.

Optional later, not part of the first path: FMOD Studio's own tutorials, only if we decide to evaluate middleware; Applio only after a consented or synthetic source voice exists; Pure Data / PlugData if procedural combat layers become interesting.

---

## 7. Owner decisions needed

Nothing below has been started. Research only.

1. **Approve or change this starter stack** before any download or install: FFmpeg (already present), Godot native audio (already present), jsfxr/Bfxr, Ardour 9.5+, Audacity 4 for learning, and a placeholder TTS front-end (Kokoro and/or Piper).
2. **DAW choice.** Ardour (recommended: official MCP, free source, Flathub is already on 9.10; official ready-to-run builds are pay-what-you-want)? REAPER (60-day eval, then USD 60 discounted if the revenue cap still applies)? Or install both and compare after one weekend of M4 work?
3. **How to get Ardour, if chosen.** Official pay-what-you-want binary, Flathub community package (`org.ardour.Ardour` 9.10.0, not vendor-supported), or build from source. Flathub is already new enough for MCP, but it is a community package.
4. **Audacity agent story.** Accept 4.0 as a human-only editor, or also keep a 3.x/Tenacity install for `mod-script-pipe`. Recommendation: human-only 4.0 until the pipe or an official MCP returns.
5. **Placeholder TTS.** Kokoro, Piper, or both for M7. Character engines wait for M8.
6. **Middleware stays deferred?** Recommendation: yes, stay on Godot native until there is a concrete interactive-music problem it cannot solve. FMOD is the fallback (Linux authoring + Godot GDExtension + a free indie tier with a logo requirement). Wwise is a poor fit without a Windows/macOS authoring box.
7. **When to do the first handmade audio trial** (the Krita-style writeup), and whether Codex should grow a matching brief. Still no download until that date is set.

---

## 8. Links (checked 2026-11-24)

All of the following returned HTTP 200 on GET unless a note says otherwise. The Player Motion course rejects `HEAD` (405) but serves the page on GET.

**Already in the project**

- Audio design: `docs/design/audio_design_document.md`
- Voice-line drafts: `docs/design/boss_voice_lines.md`
- Voice-model policy: `docs/planning/pipeline-roadmap-proposal.md` §4 and Phase G
- Art-tool pattern: `AGENTS.md` §6, `.agent/tools/find-tool.sh`, `.agent/rules/art-tools.md`, `.agent/skills/`

**Engine and learning**

- https://docs.godotengine.org/en/4.7/tutorials/audio/audio_buses.html
- https://docs.godotengine.org/en/4.7/tutorials/audio/audio_streams.html
- https://docs.godotengine.org/en/4.7/tutorials/assets_pipeline/importing_audio_samples.html
- https://docs.godotengine.org/en/4.7/getting_started/first_2d_game/07.finishing-up.html
- https://docs.godotengine.org/en/4.7/classes/class_audiostreamrandomizer.html
- https://docs.godotengine.org/en/4.7/classes/class_audiostreaminteractive.html
- https://thegodotbarn.com/contributions/tutorial/116/one-stop-shop-to-interactive-music-in-godot-part-1-audiostreamsynchronized
- https://playermotion.games/lessons/ztgc-03-make-your-own-sounds
- https://ffmpeg.org/

**DAWs and editors**

- https://ardour.org/download.html
- https://community.ardour.org/download
- https://ardour.org/news/9.5.html
- https://ardour.org/faq.html
- https://manual.ardour.org/using-control-surfaces/mcp-http/
- https://flathub.org/en/apps/org.ardour.Ardour
- https://www.reaper.fm/download.php
- https://www.reaper.fm/purchase.php
- https://github.com/vecnode/dawmcp
- https://www.audacityteam.org/
- https://www.audacityteam.org/changelog/4.0.0/
- https://github.com/xDarkzx/Audacity-MCP
- https://tech.hatada.jp/en/posts/audacity-4-scripting-not-available-yet-en
- https://tenacityaudio.org/
- https://www.ocenaudio.com/
- https://lmms.io/
- https://github.com/sorinirimies/bitwig-mcp-rs

**SFX and synths**

- https://sfxr.me/
- https://github.com/chr15m/jsfxr
- https://www.bfxr.net/
- https://github.com/zaynabed/bfxr-mcp
- https://sfbgames.itch.io/chiptone
- https://github.com/tomeyro/godot-sfxr
- https://surge-synthesizer.github.io/
- https://github.com/surge-synthesizer/surge
- https://vital.audio/
- https://github.com/claw-works/muser
- https://puredata.info/
- https://github.com/plugdata-team/plugdata

**Middleware**

- https://www.fmod.com/licensing
- https://github.com/utopia-rise/fmod-gdextension
- https://ggj.fmod.com/docs/Development/Godot/working-with-godot.html
- https://www.audiokinetic.com/download/
- https://github.com/alessandrofama/wwise-godot-integration

**Voice**

- https://huggingface.co/hexgrad/Kokoro-82M
- https://github.com/OHF-Voice/piper1-gpl
- https://github.com/nizovtsevnv/piper-mcp-server
- https://github.com/HappyMonkeyAI/speech-lab-mcp
- https://github.com/yataro-fujinaga/mcp-tts
- https://github.com/Ccccr231/gpt-soviuts-mcp
- https://github.com/litagin02/Style-Bert-VITS2
- https://voicevox.hiroshiba.jp/term/
- https://github.com/IAHispano/Applio

**Libraries**

- https://kenney.nl/support
- https://freesound.org/docs/api/terms_of_use.html
- https://sound-effects.bbcrewind.co.uk/licensing
