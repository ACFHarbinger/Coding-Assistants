# AI Game Development Guide

A working reference for using AI tools on Project Rogue Play: coding agents, image and audio generators, and the human review around them. Lessons here start from public how-we-made posts in the [2026 Epic AI MegaJam](https://itch.io/jam/2026-epic-ai-megajam) and will be updated as this project learns its own.

This guide sits next to the [Image Generation and HITL Art Pipeline Guide](image_gen/image_generation_and_hitl_art_pipeline_guide.md) and the [Short AI Animations Guide](image_gen/short_ai_animations_guide.md). Those own stills and short clips. This one owns the broader production loop: how people direct tools, how work stays consistent, and how a build is judged done.

> **This is a guide, not a rulebook.** Everything here is guidance drawn from the linked sources and from this project. Adapt it when results say otherwise. Project rules, where they exist, live outside guide files.

---

## Contents

- [1. How to use this guide](#1-how-to-use-this-guide)
- [2. People direct, tools produce](#2-people-direct-tools-produce)
- [3. Tool choices by discipline](#3-tool-choices-by-discipline)
- [4. A working loop](#4-a-working-loop)
- [5. Tests, packages, and taste](#5-tests-packages-and-taste)
- [6. Scope](#6-scope)
- [7. Consistency and provenance](#7-consistency-and-provenance)
- [8. Lessons learned](#8-lessons-learned)
- [9. Sources](#9-sources)

---

## 1. How to use this guide

Read §2–§7 before a new production push that leans on agents or generators. Add a dated row to [§8](#8-lessons-learned) when a round teaches something worth keeping, with a link or a file path. Do not treat a jam team's Unreal stack as a reason to change this project's Godot client or C++ rules core; the useful part is the process.

Jam entries were built in four days with Unreal Engine or UEFN. This project is a longer Godot 4.7.2 game. The difference in engine and calendar matters; the difference in "who decides" and "what counts as done" does not.

## 2. People direct, tools produce

The public posts agree on the same split.

- Humans set the vision, pick among options, cut features, and give final approval. Astra's AI disclosure puts it plainly: design, art direction, gameplay rules, balance, and all final approvals were made by the team ([Astra game page](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse)).
- Dusty's team wrote the same idea down before the jam: AI suggests and explains; a person picks. Nothing went into the game unreviewed. "The AI says it works" was not treated as done ([Dusty Glass Box](https://wannesdetollenaere.itch.io/dusty/devlog/1781634/glass-box-three-days-five-humans-and-one-very-busy-robot)).
- Freak Bike's table is a short version of the same split: the human rejected a first game as tasteless, cut a polished replay that was not fun, and chose the music direction; the agent wrote code, ran bot tests, and packaged builds ([Freak Bike Glass Box](https://gotoguma.itch.io/freak-bike/devlog/1780365/freak-bike-glass-box-devlog)).
- On Stunt Launch, an orchestrator session kept other sessions in sync, but four kinds of decision stayed with the owner: public steps, money outside the cap, accepting terms, and the release go ([Stunt Launch](https://gotagamee.itch.io/stunt-launch/devlog/1781541/how-stunt-launch-was-made-one-person-24-ai-sessions-one-weekend)).

For this project, that maps onto the existing stills pact: a template is drafted, the owner approves, a file is locked, then a commit is proposed. Agents draft and implement; they do not treat a generated result as shipping art or shipping code until a person has accepted it.

## 3. Tool choices by discipline

These are reported stacks, not recommendations to adopt the same vendors.

| Discipline | What jam teams reported | Sources |
| --- | --- | --- |
| Code, tooling, tests | Claude Code (often Opus 5.5, sometimes Fable / Sonnet) was the most common coding agent. Codex appeared alongside it, or for reviews and UI text. Several teams connected agents to the Unreal editor through MCP. This project already uses coding agents against Godot, GDExtension, and the repo rules in `AGENTS.md`. | [Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse), [Take'n!](https://chainsawteam.itch.io/taken/devlog/1782322/how-we-made-taken-directing-a-crew-of-ai-agents-for-four-days), [Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions), [FRAME BY FRAME](https://furkanoz.itch.io/frame-by-frame/devlog/1781965/glass-box-devlog-building-frame-by-frame-solo-in-96-hours-ue-58-mcp-multi-model-ai) |
| Stills, UI, key art | OpenAI Codex or ChatGPT image generation, Gemini-written prompts into a 2D model (Nano Banana in one solo log), then a person edits. Blind text-to-3D was weaker than 2D concepts followed by a mesh tool and a cleanup pass in Blender. | [Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse), [FRAME BY FRAME](https://furkanoz.itch.io/frame-by-frame/devlog/1781965/glass-box-devlog-building-frame-by-frame-solo-in-96-hours-ue-58-mcp-multi-model-ai), [Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions) |
| Short cinematics / video | Astra names Higgsfield for cinematics. The "A" team's ledger records Higgsfield Seedance 2.5 and MiniMax H3 / H3 Max for video (86 video outputs in four days). Clip method details from those runs were not in the summary page. | [Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse), [A, how we made it](https://html-classic.itch.zone/html/20558925/index.html) |
| Voice and SFX | ElevenLabs is the usual reported choice. One team also used a model to describe sound takes so a person could shortlist before listening to every file. | [Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse), [Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions), [A, how we made it](https://html-classic.itch.zone/html/20558925/index.html) |
| Music | Mixed. Astra: a human composer in FL Studio, most tracks remixed with Suno, one track fully generated. Others used Suno, licensed packs, or code-synthesized music with a person picking the direction. | [Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse), [Freak Bike](https://gotoguma.itch.io/freak-bike/devlog/1780365/freak-bike-glass-box-devlog) |

When a credit budget or a tool dies mid-work, FRAME BY FRAME's handoff is the pattern worth copying: keep a living spec, a plan, and a dev log, then give the next model those files rather than a chat transcript ([FRAME BY FRAME §3 and §7](https://furkanoz.itch.io/frame-by-frame/devlog/1781965/glass-box-devlog-building-frame-by-frame-solo-in-96-hours-ue-58-mcp-multi-model-ai)).

## 4. A working loop

A pattern that showed up in several of the longer logs:

1. **Write down what is true.** Malasorte kept `Docs/Stato.md` so every person and every agent knew what was in `main`, who held which files, and which lessons had already been learned. Agents read it before touching code and updated it in the same push ([Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions)). Dusty did the same with a shared `CLAUDE.md` that grew to 211 dated entries ([Dusty](https://wannesdetollenaere.itch.io/dusty/devlog/1781634/glass-box-three-days-five-humans-and-one-very-busy-robot)). This repo already has `AGENTS.md` as the rules file and `docs/` for guidance; a short running status note is still useful when several agents work at once.
2. **Give each session one job, and one writer per file.** Stunt Launch and Take'n! both found that two sessions writing the same asset will collide. Take'n! also found that several sessions in one checkout treat each other's uncommitted work as breakage; one worktree (or equivalent isolated checkout) per session avoided that ([Take'n!](https://chainsawteam.itch.io/taken/devlog/1782322/how-we-made-taken-directing-a-crew-of-ai-agents-for-four-days), [Stunt Launch](https://gotagamee.itch.io/stunt-launch/devlog/1781541/how-stunt-launch-was-made-one-person-24-ai-sessions-one-weekend)).
3. **Prefer text you can merge.** Malasorte regenerated binary assets from scripts rather than merging editor files ([Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions)).
4. **Log the prompt, then the rewrite.** Dusty logged 323 prompts, each rewritten with a goal, requirements, constraints, and a "done when" line. Three failed outright; twelve half-worked; the rest did what was asked, which was not always what was meant ([Dusty](https://wannesdetollenaere.itch.io/dusty/devlog/1781634/glass-box-three-days-five-humans-and-one-very-busy-robot)).
5. **Keep reports in files.** Messages between sessions get lost. Stunt Launch's first piece of advice is to write reports to disk ([Stunt Launch](https://gotagamee.itch.io/stunt-launch/devlog/1781541/how-stunt-launch-was-made-one-person-24-ai-sessions-one-weekend)).
6. **Leave overnight work a written permission list.** Malasorte gave a lone night-time agent a short list of what it could do and a condition for pushing ([Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions)).

## 5. Tests, packages, and taste

Automated tests and a person's play-through catch different things.

- Take'n! split tests into engine-free plan checks that compile in seconds, and in-game runtime tests that set only the starting state and let the simulation run. That let many agents change the same world without opening the editor for every check ([Take'n!](https://chainsawteam.itch.io/taken/devlog/1782322/how-we-made-taken-directing-a-crew-of-ai-agents-for-four-days)).
- Malasorte's editor tests were green on a crash that appeared only in a packaged build, 61 seconds after launch. They added a forced collection in the self-test and required each package to stay up for 100 seconds ([Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions)). FRAME BY FRAME also found cook failures and a packaged-only crash that the editor run did not show ([FRAME BY FRAME §6](https://furkanoz.itch.io/frame-by-frame/devlog/1781965/glass-box-devlog-building-frame-by-frame-solo-in-96-hours-ue-58-mcp-multi-model-ai)).
- The jam page's own tip is to package a test build early, not on the last day ([jam overview](https://itch.io/jam/2026-epic-ai-megajam)). Take'n! packaged two hours before the deadline and then found editor-only constructors and an uncooked sky. Freak Bike's packager reported success while a running game window had left the old executable in place; they started checking for running instances and printing a line only the new build contains.
- Turn a vague complaint into a check. "Hard to hit" became a 720-shot aim test; "messages cover the middle of the view" became a box that HUD screenshots have to clear ([Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions)).
- Tests do not judge fun or look. Dusty reverted a technically correct effect after a person saw it. Freak Bike's bot playthroughs proved scenes could be finished; the director still threw out the first game and later cut the replay. Stunt Launch: "AI testers follow the hints. The person finds what they cannot."
- Show options before polishing. Dusty's log entry after a wasted polish pass: show a screenshot and two or three options first.

For this repo, that supports the existing CTest / headless Godot smoke path in [`docs/TESTING.md`](../../TESTING.md), plus an actual packaged or exported play of any build that is about to be shown or committed as playable.

## 6. Scope

A finished, smaller game beat an ambitious broken one in the jam's own tips, and in the posts.

- Astra's public prologue is four battles, three cinematics, and a final boss. That is a useful shape for a vertical slice: a short run with a few presented scenes, not a feature film ([Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse)).
- Dusty cut companion, possession, and XP on the second day, then had the agent rewrite the backlog so the board no longer described cut work ([Dusty](https://wannesdetollenaere.itch.io/dusty/devlog/1781634/glass-box-three-days-five-humans-and-one-very-busy-robot)).
- Take'n! cut three unfinished features in the last ninety minutes rather than ship them half-done ([Take'n!](https://chainsawteam.itch.io/taken/devlog/1782322/how-we-made-taken-directing-a-crew-of-ai-agents-for-four-days)).
- FRAME BY FRAME found AI poor at spatial level design and hand-built all four scenes, calling that the highest-leverage human decision of the jam ([FRAME BY FRAME §5 and §7](https://furkanoz.itch.io/frame-by-frame/devlog/1781965/glass-box-devlog-building-frame-by-frame-solo-in-96-hours-ue-58-mcp-multi-model-ai)).
- When taste is the question, Malasorte built two complete interface directions and played both, instead of arguing from mockups ([Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions)).

Short scene clips follow the same idea: a handful of short clips from locked key art, as in the [Short AI Animations Guide](image_gen/short_ai_animations_guide.md), rather than long-form video.

## 7. Consistency and provenance

- Lock a look with a written style and with reference images, then edit. A's prompt fix for a default costume the model kept inventing was to name only what the character does wear ([A, how we made it](https://html-classic.itch.zone/html/20558925/index.html)). The stills guides already describe that habit for this project.
- A person picks generated assets, including audio takes, rather than dumping a batch into the build ([Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions)).
- Check claims against ledgers before anything is public. Stunt Launch warns that fast writers produce stale documents ([Stunt Launch](https://gotagamee.itch.io/stunt-launch/devlog/1781541/how-stunt-launch-was-made-one-person-24-ai-sessions-one-weekend)).
- If generated pixels, sound, or text ship, record the model, prompt or session, date, and use, and follow the Steam AI disclosure note already in [`docs/moon/ROADMAP.md`](../../moon/ROADMAP.md) §7.

## 8. Lessons learned

Add new rows at the top as this project learns them. The rows below are from the sources in §9, written so they can be reused here.

| Date | Lesson | Source |
| --- | --- | --- |
| 2026-11-18 | Humans keep taste, cuts, and final approval; agents draft, implement, and test. | [Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse), [Dusty](https://wannesdetollenaere.itch.io/dusty/devlog/1781634/glass-box-three-days-five-humans-and-one-very-busy-robot), [Freak Bike](https://gotoguma.itch.io/freak-bike/devlog/1780365/freak-bike-glass-box-devlog) |
| 2026-11-18 | A living status file or shared agent memory stops repeated mistakes when many sessions run at once. | [Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions), [Dusty](https://wannesdetollenaere.itch.io/dusty/devlog/1781634/glass-box-three-days-five-humans-and-one-very-busy-robot) |
| 2026-11-18 | Editor tests are not a packaged build. Package early, and keep the package running long enough to catch late startup faults. | [Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions), [Take'n!](https://chainsawteam.itch.io/taken/devlog/1782322/how-we-made-taken-directing-a-crew-of-ai-agents-for-four-days), [jam tips](https://itch.io/jam/2026-epic-ai-megajam) |
| 2026-11-18 | One job and one writer per session or file; isolated checkouts if several agents work in parallel. | [Take'n!](https://chainsawteam.itch.io/taken/devlog/1782322/how-we-made-taken-directing-a-crew-of-ai-agents-for-four-days), [Stunt Launch](https://gotagamee.itch.io/stunt-launch/devlog/1781541/how-stunt-launch-was-made-one-person-24-ai-sessions-one-weekend) |
| 2026-11-18 | When a model or credit budget changes mid-work, hand the next model a written spec, plan, and log, not only a chat. | [FRAME BY FRAME](https://furkanoz.itch.io/frame-by-frame/devlog/1781965/glass-box-devlog-building-frame-by-frame-solo-in-96-hours-ue-58-mcp-multi-model-ai) |
| 2026-11-18 | Show two or three options (and a screenshot) before polishing. Playtest for fun and readability, not only for passing tests. | [Dusty](https://wannesdetollenaere.itch.io/dusty/devlog/1781634/glass-box-three-days-five-humans-and-one-very-busy-robot), [Cut the Reality](https://ayayca.itch.io/cut-the-reality/devlog/1779979/cut-the-reality-glass-box-devlog) |
| 2026-11-18 | Cut unfinished work rather than shipping it half-done; a small finished slice (Astra's prologue shape) is easier to present. | [Take'n!](https://chainsawteam.itch.io/taken/devlog/1782322/how-we-made-taken-directing-a-crew-of-ai-agents-for-four-days), [Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse) |
| 2026-11-18 | AI can be strong at systems code and weak at spatial feel; some layouts are still worth building by hand. | [FRAME BY FRAME](https://furkanoz.itch.io/frame-by-frame/devlog/1781965/glass-box-devlog-building-frame-by-frame-solo-in-96-hours-ue-58-mcp-multi-model-ai) |

## 9. Sources

- [2026 Epic AI MegaJam](https://itch.io/jam/2026-epic-ai-megajam)
- [ASTRA: The Twelve of the Eclipse](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse) (game page). The page says a full development log is linked on the jam submission; the public rate page at [rate/5375705](https://itch.io/jam/2026-epic-ai-megajam/rate/5375705) did not expose that link when fetched on 2026-11-18, and no separate log was found.
- [How we made Take'n!](https://chainsawteam.itch.io/taken/devlog/1782322/how-we-made-taken-directing-a-crew-of-ai-agents-for-four-days)
- [How we made Malasorte](https://fantastico-studio.itch.io/malasorte/devlog/1780578/how-we-made-malasorte-three-people-four-days-about-230-ai-agent-sessions)
- [Dusty Glass Box](https://wannesdetollenaere.itch.io/dusty/devlog/1781634/glass-box-three-days-five-humans-and-one-very-busy-robot)
- [How Stunt Launch was made](https://gotagamee.itch.io/stunt-launch/devlog/1781541/how-stunt-launch-was-made-one-person-24-ai-sessions-one-weekend)
- [FRAME BY FRAME Glass Box](https://furkanoz.itch.io/frame-by-frame/devlog/1781965/glass-box-devlog-building-frame-by-frame-solo-in-96-hours-ue-58-mcp-multi-model-ai)
- [Freak Bike Glass Box](https://gotoguma.itch.io/freak-bike/devlog/1780365/freak-bike-glass-box-devlog)
- [Cut the Reality Glass Box](https://ayayca.itch.io/cut-the-reality/devlog/1779979/cut-the-reality-glass-box-devlog)
- [A: how we made it](https://html-classic.itch.zone/html/20558925/index.html) (package also linked from [witnesstodark.itch.io/a-devlog](https://witnesstodark.itch.io/a-devlog))
