# Dimension 05 — AI-Augmented Programming Workflows for Game Development

**Research date:** October 2026
**Audience:** Senior software engineer (math optimization + ML background), solo / 1–3 person team, building an anime-style roguelike deckbuilder.
**Method:** 30 independent English web searches across five areas: (1) state of agentic coding tools 2026 + measured productivity evidence; (2) LLM tooling for game engines (MCP for Godot/Unity/Blender, language-specific performance); (3) tiered AI-involvement workflows (Q&A → boilerplate → architecture implementation → full feature implementation); (4) risks (quality, IP, skill atrophy, context engineering); (5) practical indie stacks.

Each evidence entry: **Claim / Source / URL / Date / Excerpt / Context / Confidence**.

---

## Section 1 — State of Agentic Coding Tools in 2026

### 1.1 Measured productivity evidence (including skeptical findings)

**[E1] METR 2025 RCT: experienced open-source devs were 19% SLOWER with AI tools, while believing they were 20% faster.**
- Source: Becker et al. (METR), "Measuring the Impact of Early-2025 AI on Experienced Open-Source Developer Productivity"
- URL: https://arxiv.org/pdf/2507.09089
- Date: July 2025
- Excerpt: "When AI tools are allowed, developers primarily use Cursor Pro... Before starting tasks, developers forecast that allowing AI will reduce completion time by 24%. After completing the study, developers estimate that allowing AI reduced completion time by 20%. Surprisingly, we find that allowing AI actually increases completion time by 19%—AI tooling slowed developers down."
- Context: 16 experienced OSS devs, 246 real tasks (~2h each), on mature repos (~23k stars, ~1.1M LOC) they knew for ~5 years; random assignment per task. The perception-reality inversion (believed +20%, actual −19%) is the durable result; slowdown traced largely to review/integration overhead of generated output. Caveat: snapshot of early-2025 tools (Cursor Pro + Claude 3.5/3.7 Sonnet) on unfamiliar-to-AI mature codebases — NOT greenfield game prototyping.
- Confidence: High (peer-circulated RCT, primary source).

**[E2] METR 2026 follow-up: later tools show some speedup, but the design can no longer measure it reliably.**
- Sources: METR study design update (Feb 24, 2026), reported by bigideasdb.com and arXiv 2606.20882
- URLs: https://bigideasdb.com/vibe-coding-statistics-2026 ; https://arxiv.org/html/2606.20882v1
- Date: Feb 2026 / Sep 2026
- Excerpt: "METR's late-2025 follow-up (57 developers, 800+ tasks) estimated an 18% speedup for returning developers and 4% for new ones, but METR says selection effects make the data unreliable... 30% to 50% of developers in the follow-up said they skipped submitting some tasks because they did not want to do them without AI." And: "METR's own read is that the tools likely do speed developers up in early 2026, but that this design can no longer size the effect."
- Context: By 2026 developers refuse to work without AI even when paid to — itself an adoption/dependence signal. Lesson: measure your own throughput rather than trusting feelings; perceived speedup systematically exceeds real speedup.
- Confidence: Medium-High (METR's own update; secondhand reporting but consistent across two sources).

**[E3] Vendor/lab studies show large gains on narrow or structured tasks — results conflict because context differs.**
- Source: "The Productivity-Reliability Paradox: Specification-Driven Governance for AI-Augmented Software Development" (arXiv survey, May 2026)
- URL: https://arxiv.org/html/2605.01160v1
- Date: 2026-05-01
- Excerpt: "GitHub's controlled study reported developers with Copilot completed tasks 55–56% faster (Peng et al. 2023). McKinsey's laboratory experiment found tasks completed up to twice as fast (McKinsey, 2023). Google's enterprise randomized controlled trial measured a 21% speedup (Paradkar et al. 2024)... Google's 2024 DORA report associated a 25% increase in AI adoption with a 7.2% decrease in delivery stability. GitClear's analysis of 153 million changed lines projected a doubling of code churn by 2024."
- Context: The reconciliation pattern (also stated by Uvik [E4]): +55% on well-scoped greenfield tasks, −19% on complex familiar codebases. For a solo dev writing a new game, the workload looks much more like the former than the METR setting.
- Confidence: High (survey of primary studies).

**[E4] "The delta is the structure of the inputs and the seniority of the human reviewing the diff."**
- Source: Uvik Software, AI-Augmented Software Engineering page
- URL: https://uvik.net/services/ai-augmented-software-development/
- Date: 2026-09-16
- Excerpt: "Same class of tools. Opposite outcomes. The delta is the structure of the inputs and the seniority of the human reviewing the diff. AI multiplies whatever it is given: hand it juniors and loose tickets, it produces rework at machine speed. Hand it senior engineers and disciplined artifacts, the velocity compounds."
- Context: Vendor page, but it articulates the consensus synthesis of E1–E3. Directly relevant: the user is a senior engineer, the best-positioned demographic.
- Confidence: Medium (vendor opinion, but consistent with RCT evidence).

**[E5] Stack Overflow 2025: adoption near-universal, trust low and falling; skepticism rises with experience.**
- Sources: Stack Overflow 2025 Developer Survey via saaswhizz.com and interclypse.com
- URLs: https://www.saaswhizz.com/ai-coding-tools-for-developers-10-best-picks-and-hidden-risks/ ; https://interclypse.com/happenings/the-ai-trust-gap-what-developers-actually-believe-about-ai-code
- Date: 2025 survey; analyses 2026
- Excerpt: "84% of respondents use or plan to use AI coding tools... 46% actively distrust the accuracy of AI tools while 33% trust them... 3% report highly trusting AI-generated output, dropping to 2.6% among experienced developers... 20% of experienced developers report highly distrusting it, the highest rate of any segment." Also: "45% of developers say debugging AI-generated code takes longer than writing it themselves."
- Context: Why devs still ask humans: 75.3% don't trust AI answers; 61.3% "want to fully understand their own code" — the comprehension-debt motive. Plan for verification time; it is not optional overhead.
- Confidence: High (large primary survey).

### 1.2 Tool landscape, capabilities, pricing (Aug–Oct 2026 snapshot)

**[E6] Terminal-Bench 2.1 leaderboard + agent comparison: CLI agents (Claude Code, Codex CLI, Gemini CLI) are the measured frontier; IDE agents (Cursor, Copilot, Windsurf) are unbenchmarked but ergonomically different.**
- Source: Morph, "AI Coding Agent (2026): Ranked by Terminal-Bench, Price, and Source"
- URL: https://www.morphllm.com/ai-coding-agent
- Date: 2026-10-06 (data as of Aug 21, 2026)
- Excerpt: "Agents ship in three shapes. Terminal CLIs (Claude Code, Codex CLI, opencode, Aider, Gemini CLI) run in a shell against a local checkout. IDE extensions (Cursor, Cline, Kilo Code, Copilot agent mode) run the same loop inside the editor with a diff view and approval steps. Cloud runners (Codex on the web, Devin, the Copilot coding agent) execute in a hosted sandbox and return a pull request." Leaderboard: Codex CLI (GPT-5.6 Sol) 89.5%, Claude Code (Opus 5) 89.1% TB 2.1; Gemini CLI 70.7%. Prices: Codex free/Plus $20/mo; Claude Code Pro $20/mo; Gemini CLI free; Cursor Pro $20/mo; Copilot Pro $10/mo; opencode/Cline free BYOK.
- Context: Independent harness runs by Artificial Analysis; vendor-submitted entries flagged as not directly comparable. Pricing volatile in 2026 — verify before subscribing.
- Confidence: Medium-High (aggregator citing independent benchmark; fast-moving data).

**[E7] Cursor vs Windsurf vs Copilot vs Cline: Cursor most mature agent mode; Copilot cheapest and GitHub-integrated; all shifted to usage/credit metering in 2026.**
- Source: PromptQuorum comparison (no affiliate links)
- URL: https://www.promptquorum.com/power-local-llm/cursor-vs-windsurf-vs-copilot-cline
- Date: 2026-09-03
- Excerpt: "Cursor is the best all-around agentic AI coding assistant for 2026 for most professional developers, GitHub Copilot is the safer default for teams standardized on GitHub or Azure, and Cline is the best free option... Windsurf now costs the same as Cursor Pro ($20/month, up from $15)... GitHub Copilot moved to usage-based AI-credit billing on June 1, 2026. Pro is $10/month with $15 of included AI credits; Pro+ is $39/month; a new Max tier is $100/month."
- Context: "Pricing in this category has been unusually volatile in 2026... treat every dollar figure here as an August 2026 snapshot."
- Confidence: Medium-High.

**[E8] Claude Code pricing routes: subscription vs API — match the meter to work rhythm.**
- Source: getcreatr.com Claude Code Pricing 2026; blog.reviewaitool.com
- URLs: https://getcreatr.com/claude-code-pricing-2026 ; https://blog.reviewaitool.com/2026/09/07/claude-code-pricing-2026/
- Date: Sep 2026
- Excerpt: "Steady daily coding, solo dev → Max 5x subscription (~$100/mo)... Light or occasional help → Pro subscription (~$20/mo)... Bursty or seasonal use → API pay-as-you-go." And: "Claude Code makes the most sense when you want an agent operating across the repository from the terminal rather than a smarter autocomplete box."
- Context: For a solo game dev coding daily, ~$20–100/mo flat subscription beats per-token API. Treat the agent as "an implementation partner, not an autonomous employee" — include review time in ROI.
- Confidence: Medium (third-party pricing guides; directionally reliable).

**[E9] Aider: free open-source terminal pair programmer, BYO API key, works with any LLM; writes 70–80% of its own code.**
- Source: Tooliverse Aider Review 2026
- URL: https://tooliverse.ai/tools/aider
- Date: 2026-09-17
- Excerpt: "Aider is free and open source. You only pay for usage of the underlying LLM API... Aider writes most of its own code — usually about 70-80% of the new code in each release, based on statistics computed from the git commit history."
- Context: Git-native (commits per change — good for reviewing/reverting AI edits). Strong fit for tier-(b)/(c) boilerplate generation in a terminal-centric workflow.
- Confidence: Medium-High.

**[E10] Security: ~44% of AI code-generation tasks introduced a risky vulnerability; AI writes ~half of committed code.**
- Source: Veracode 2026 GenAI Code Security Report via saaswhizz.com
- URL: https://www.saaswhizz.com/ai-coding-tools-for-developers-10-best-picks-and-hidden-risks/
- Date: 2026-09-19
- Excerpt: "Veracode's 2026 GenAI Code Security Report found that roughly 44% of AI code generation tasks introduced a risky security vulnerability in tests, and the average security pass rate of 56% is barely changed from 55% in the first report... run static analysis, dependency checks, and secret scanning on AI-generated changes."
- Context: Matters less for a single-player offline deckbuilder than for SaaS, but any online features (leaderboards, telemetry, account systems) inherit this risk.
- Confidence: Medium-High (vendor security report; consistent with CodeRabbit E12).

**[E11] Sonar 2026 State of Code: verification is the bottleneck — 96% don't fully trust AI code, only 48% always review it; ~24% of the week goes to checking AI output.**
- Sources: Sonar community announcement; SonarSource blog; The New Stack
- URLs: https://community.sonarsource.com/t/results-from-the-2026-state-of-code-developer-survey-are-here/172502 ; https://www.sonarsource.com/blog/state-of-code-developer-survey-report-the-current-reality-of-ai-coding/ ; https://thenewstack.io/agentic-ai-verification-impact/
- Date: Jan 2026
- Excerpt: "96% of developers do not fully trust AI-generated code without manual intervention... teams reporting they spend nearly a quarter of their work week (24%) merely checking, fixing, and validating the reliability of AI output." And: "AI accounts for 42% of committed code today and is expected to reach 65% by 2027... 38% of developers report that reviewing AI code requires more effort than reviewing code written by human colleagues."
- Context: 1,100+ professional developers. The productivity tax to budget: review time is real and must be priced into any tier-(c)/(d) workflow.
- Confidence: High (primary vendor survey, large n).

**[E12] CodeRabbit: AI-generated PRs carry 1.7× more issues than human code (logic 1.75×, security 1.57×, XSS 2.74×).**
- Source: tech-insider.org summarizing CodeRabbit's Dec 2025 analysis of 470 open-source PRs
- URL: https://tech-insider.org/ie/ai-code-quality-crisis-2026/
- Date: 2026-07-10
- Excerpt: "CodeRabbit's review of 470 open-source pull requests found AI-generated code carries 1.7 times more defects than code written by humans... Logic and correctness errors 1.75x higher... Security findings 1.57x higher."
- Context: Correlational (PRs flagged as AI-authored), not randomized, but converges with Sonar/Veracode/GitClear. Implication: automated gates (tests, lint, static analysis) are mandatory when AI writes most of the code.
- Confidence: Medium (vendor study, plausible, aligns with other sources).

**[E13] Usage intensity: Claude Code users average ~20 hours/week in the tool (Anthropic study of ~400k sessions, ~235k users); ~47% of code fully agent-generated per JetBrains 2026 survey (self-reported).**
- Sources: godfaddaai market thesis doc citing Anthropic agentic-coding study; fluryjanis.github.io summarizing JetBrains 2026 Developer Ecosystem Survey (15,000+ devs)
- URLs: https://github.com/godfaddaai/multiplayer-ai/blob/main/docs/MARKET-THESIS.md ; https://fluryjanis.github.io/frog1230.github.io/blog/What-Percentage-of-Software-Is-AI-Generated-in-2026.html
- Date: 2026
- Excerpt: "Anthropic's 2026 study analyzed roughly 400,000 Claude Code sessions from about 235,000 people and reports that Claude Code users average 20 hours per week in the tool." And: "47% fully generated by AI agents, 38% written with some AI assistance, 27% fully written manually... (midpoint averages, self-reported, can exceed 100%)."
- Context: By late 2026, agentic coding is the mainstream default, not an experiment. Google's own figure: 75% of new code AI-generated and approved by engineers (Apr 2026).
- Confidence: Medium (self-reported surveys + vendor telemetry).

---

## Section 2 — LLM Tooling for Game Engines

### 2.1 MCP servers and engine integration

**[E14] Unity: mature MCP ecosystem; IvanMurzak/Unity-MCP offers full AI develop-and-test loop, works inside the compiled game, free, any agent.**
- Source: GitHub — IvanMurzak/Unity-MCP
- URL: https://github.com/ivanmurzak/unity-mcp
- Date: accessed Oct 2026
- Excerpt: "AI Skills, MCP Tools, and CLI for Unity Engine. Full AI develop and test loop... Any C# method may be turned into a tool by a single line. Works with Claude Code, Gemini, Copilot, Cursor... Unlike other tools, this plugin works inside your compiled game, allowing for real-time AI debugging."
- Context: Install via `npm install -g unity-mcp-cli` + `.unitypackage`/OpenUPM; supports ~15 AI agents. Alternative: CoderGamester/mcp-unity (1.8k stars, MIT, 30+ tools: GameObject manipulation, scene management, test execution, recompilation).
- Confidence: High (primary repo).

**[E15] Unity shipped an official MCP server with Unity AI Open Beta (May 4, 2026), Unity 6+, $10/mo after trial.**
- Source: happymanic.com Game Dev MCP Guide
- URL: https://happymanic.com/gamedev/mcp/
- Date: 2026-04-16 (guide); Unity AI launched May 4, 2026
- Excerpt: "Official Unity MCP Server shipping with Unity AI Open Beta (launched May 4, 2026 for all Unity 6 developers). Exposes real-time scene state — GameObjects, components, physics settings, console logs — to external AI coding agents in Claude Code, Cursor, Windsurf, and VS Code Copilot... Personal users: 14-day free trial, then $10/month subscription required even when supplying your own model keys."
- Context: Engine vendors now treat agent access as a first-class surface.
- Confidence: Medium (third-party guide).

**[E16] Godot: no official AI assistant, but a dense third-party ecosystem — in-editor agents (Ziva, Gamedev AI, Fennara, AI Assistant Hub) and MCP bridges (Coding-Solo/godot-mcp 5.7k★, hi-godot/godot-ai 46 tools, tomyud, KeeVeeG, Beckett, GDAI MCP).**
- Sources: Ziva.sh comparison pages (vendor-authored but with documented per-tool checks)
- URLs: https://ziva.sh/blogs/best-ai-tools-for-godot-game-engine ; https://ziva.sh/blogs/ai-copilot-inside-godot-editor
- Date: Sep 2026
- Excerpt: "Godot ships no AI assistant... AI comes from editor plugins installed through the Asset Library or a zip, from MCP servers that connect an outside agent to the editor, or from external editors such as Cursor." Open-source leaders: "Coding-Solo/godot-mcp (MIT, 5.7k stars, 14 tools for launching the editor, running the project and capturing debug output) and hi-godot/godot-ai (MIT, 46 tools and 120+ operations, Godot 4.7+)."
- Context: Best-in-class MCP bridges let an agent read the scene tree, read editor errors WITH file/line, run the game, send input, and screenshot the viewport. Caveats documented: tomyud's plugin writes to disk so Ctrl+Z doesn't reach AI changes (use its mcp_undo); one editor instance at a time.
- Confidence: Medium-High (vendor page but specific, dated, version-checked claims).

**[E17] Blender MCP (ahujasid/blender-mcp et al.): real two-way control — read scene, create/modify objects, run Python, render and SEE the result — but weak at organic modeling, clean topology, and complex node graphs.**
- Sources: MindStudio real-world performance review; clskillshub workflow guide
- URLs: https://www.mindstudio.ai/blog/claude-blender-mcp-real-world-performance ; https://clskillshub.com/blog/claude-blender-3d-modeling-workflow
- Date: May 2026
- Excerpt: "Trying to get Claude to model a human face, a realistic tree, or anything with nuanced surface detail is a lesson in patience... Node-based workflows — Geometry Nodes, complex material networks — are difficult... Think of it as a rapid prototyping tool rather than a modeling replacement." Setup: install add-on → Start MCP Server (port 9876) → add `uvx blender-mcp` to Claude Desktop config (~8 min).
- Context: For an anime-style 2D deckbuilder, Blender is peripheral (maybe card-frame mockups, promo renders); treat MCP as a prototyping/accelerant tool, not an asset pipeline.
- Confidence: High (hands-on review with explicit failure modes).

**[E18] Blender MCP guardrails (transferable to engine MCPs generally): sandbox file first, disable destructive tools, save before multi-step operations.**
- Source: clskillshub.com (E17)
- Excerpt: "Sandbox first, always. Even with MCP, point Claude at a sandbox.blend until you trust a particular workflow. Claude WILL occasionally call delete_object with the wrong target if your prompt is ambiguous... Disable destructive tools when not needed... Save before complex multi-step prompts."
- Context: Directly applicable pattern for Godot/Unity MCP: use the tool allowlist, work on a branch, checkpoint before agent runs.
- Confidence: High as practice guidance.

### 2.2 Measured LLM performance on game-dev tasks

**[E19] GameDevBench (arXiv 2602.11103, Feb 2026; ICML 2026 camera-ready): 333 real Godot 4 tasks; best agent (Oct 2026) scores only ~70%; gameplay logic is easiest (~51%), 2D graphics/UI hardest (~32–33%); screenshots+video feedback adds ~11 points.**
- Sources: arXiv paper; waynchi.github.io/gamedevbench; benchlm.ai leaderboard; ziva.sh summary
- URLs: https://arxiv.org/html/2602.11103v1 ; https://waynchi.github.io/gamedevbench/ ; https://benchlm.ai/benchmarks/gamedevbench ; https://ziva.sh/blogs/best-ai-coding-assistant-for-godot
- Date: Feb–Oct 2026
- Excerpt: "We found that while agents are increasingly capable, they still struggle with the majority of game development tasks. Without additional support, the best agent succeeds at only 47.0% of the tasks... agents perform almost two times better when tackling gameplay-oriented tasks compared to graphics tasks." Leaderboard (Aug 13, 2026): Claude Fable 5 xhigh in Claude Code 67.3% ±5.0; GPT-5.6 Sol xhigh in Codex 63.7% ±5.2 (ziva.sh's Oct 9 check lists GPT-6.1 Sol 69.97%). "Letting agents see screenshots and gameplay video consistently boosts performance (41.1%→52.0%, GPT-5.4)."
- Context: Tasks average 4.7 files / ~106–114 LOC / 3.2 filetypes — 3× SWE-bench complexity. Deterministic verification via Godot's own testing framework. KEY IMPLICATION for a deckbuilder: card logic, state machines, combat math = gameplay-logic tier where agents are strongest; shaders, animation polish, UI layout = where agents fail most and need visual feedback loops.
- Confidence: High (peer-reviewed benchmark + live leaderboard).

**[E20] GameCraft-Bench: end-to-end "build a playable game in Godot 4" tops out at ~41% — full-game one-shot generation is NOT solved.**
- Source: Scriptwonder/awesome-game-gen curated paper list
- URL: https://github.com/Scriptwonder/awesome-game-gen
- Date: 2026-05-04
- Excerpt: "First benchmark to evaluate coding agents on end-to-end generation of complete, playable games inside a real engine (Godot 4)... 140 tasks over 15 game families, where the strongest agent (Claude Code, Opus-4.7 high) scores only 41.46% and Codex (GPT-5.5 high) 39.49%, with most agents below 40%."
- Context: Reinforces tier discipline: agents implement well-specified features; they cannot yet replace the human as game designer/architect. Also GBQA: best agent finds only 48.4% of human-verified bugs in running web games — AI QA is assistive, not sufficient.
- Confidence: Medium-High (paper summaries on curated list).

**[E21] GDScript-specific risk: models mix Godot 3 and Godot 4 syntax (KinematicBody2D, yield); mitigation is version pinning in AGENTS.md + headless parse checks.**
- Source: ziva.sh best-ai-coding-assistant-for-godot FAQ
- URL: https://ziva.sh/blogs/best-ai-coding-assistant-for-godot
- Date: 2026-09-19
- Excerpt: "An assistant can produce Godot 3 syntax for a Godot 4 project. State your engine version, check the script with Godot and run the scene... Godot 4 changed classes and keywords, so old forms such as KinematicBody2D and yield cause errors. Specify the engine version in AGENTS.md, check syntax with godot --headless --check-only --script <file>.gd, then run the game."
- Context: No public benchmark isolates GDScript vs C# vs Lua LLM quality (searches returned nothing direct), but the mechanism is training-data volume: expect weaker, version-confused output in GDScript than in Python/C#/JS. Mitigate with explicit version statements, lint (`gdlint`), and parse checks in the loop.
- Confidence: High for the failure mode (widely documented); Medium for relative severity.

---

## Section 3 — The Spectrum of AI Involvement: Documented Workflows per Tier

### Tier (a) — Q&A-only in browser
**[E22] Browser Q&A is the context-switch floor; even indie Godot devs call copy-paste-into-ChatGPT the baseline to beat.**
- Source: viblo.asia "11 Godot AI plugins 2026" (2-year Godot dev); ziva.sh store page
- URL: https://viblo.asia/p/so-sanh-11-plugin-ai-cho-godot-nam-2026-bNVQGormJvR ; https://store.godotengine.org/asset/ziva/ziva/
- Date: Jul 2026
- Excerpt: "Using ChatGPT or Claude in a browser tab means constant context switching — copy code, explain your project structure, paste the response back, fix the imports."
- Context: Tier (a) remains right for: architecture questions, algorithm advice (e.g., card-pool balancing math, RNG design), engine-version gotchas, and rubber-ducking — anything where you don't want AI text in the repo. Zero IP contamination of the codebase, zero review burden, but highest per-answer friction.
- Confidence: Medium-High.

### Tier (b) — CLI tools generating boilerplate
**[E23] Anthropic's official Claude Code best practices: CLAUDE.md is the contract; TDD-with-agent is the flagship verifiable workflow; screenshot iteration for UI.**
- Source: Anthropic, "Claude Code: Best practices for agentic coding" (Apr 18, 2025), via SlideShare capture + Scribd + aiagenteconomy summary
- URLs: https://www.anthropic.com/engineering/claude-code-best-practices (archived at https://www.slideshare.net/slideshow/claude-code-best-practices-_-anthropic-pdf/283584350)
- Date: Apr 2025 (still canonical in 2026)
- Excerpt: "CLAUDE.md is a special file that Claude automatically pulls into context... Common bash commands, core files and utility functions, code style guidelines, testing instructions." TDD workflow: "1. Ask Claude to write tests based on expected input/output pairs... 2. Tell Claude to run the tests and confirm they fail... 3. Commit the tests... 4. Ask Claude to write code that passes the tests, instructing it not to modify the tests... it can help to ask it to verify with independent subagents that the implementation isn't overfitting to the tests." UI: "Give Claude a visual mock... take screenshots of the result, and iterate until its result matches the mock."
- Context: Anthropic's internal Security Engineering team pattern: "pseudocode first → guided TDD → periodic check-ins." Also: "Checkpoint frequently and be willing to restart. Don't try to salvage a bad trajectory."
- Confidence: High (vendor primary source).

**[E24] Aider's git-native loop makes tier-(b) boilerplate generation auditable by construction.**
- Source: Tooliverse (E9)
- Context: Every Aider edit is a git commit; review = `git diff`, revert = `git revert`. For boilerplate (data schemas for cards, enum definitions, save-system serialization), this is the lowest-friction safe tier.
- Confidence: Medium.

### Tier (c) — Implementing pre-designed architecture
**[E25] Spec-driven development (SDD) is 2026's dominant pattern for this tier: write the spec, agent implements, human reviews artifacts at stage gates.**
- Sources: GitHub Spec Kit review (vibecoding.app); AWS Kiro reviews; braiviq playbook; shiplight guide
- URLs: https://vibecoding.app/blog/spec-kit-review ; https://vibecoding.app/blog/kiro-review ; https://www.braiviq.com/playbook/spec-driven-development-2026-write-the-spec-not-the-prompt-ai-coding-agents-playbook ; https://www.shiplight.ai/blog/what-is-spec-driven-development
- Date: Jul–Sep 2026
- Excerpt: "Spec Kit is a workflow scaffold... Constitution → Spec → Plan → Tasks → Implement → Converge... this creates explicit control points where you can reject or refine before the code changes multiply." Kiro: "generates a requirements document in EARS notation, a design document, and a task list before any code is written... property-based testing checks the result against the spec." Claimed outcomes: "teams reporting an order of magnitude fewer 'regenerate from scratch' cycles and 40-hour features shipped in under 8 hours of human time."
- Context: Spec Kit is agent-agnostic (works with Copilot, Claude Code, Gemini CLI; `uv tool install specify-cli`); Kiro is a spec-native IDE ($20/mo Pro, Claude models via Bedrock); DIY equivalent = markdown specs under `/specs` + Claude Code + hooks. For a senior dev: write the card-effect DSL, combat state machine, and run-generation architecture yourself as specs; let the agent implement against them.
- Confidence: High for the workflow pattern; Low-Medium for the magnitude claims (vendor/anecdotal).

**[E26] AGENTS.md/CLAUDE.md engineering: short, concrete, scoped; layered files; never the only enforcement.**
- Sources: agenhood.dev AGENTS.md best practices; kingy.ai AGENTS.md guide
- URLs: https://agenhood.dev/blog/agents-md-best-practices ; https://kingy.ai/blog/the-definitive-guide-to-agents-md-what-it-is-how-to-use-it-and-why-it-matters/
- Date: Jul 2026
- Excerpt: "Codex has a default combined project-doc limit of 32 KiB. Claude docs recommend keeping each CLAUDE.md under 200 lines... short, concrete, and scoped beats long and stale." Empirical study of 253 CLAUDE.md files: "Build and Run appeared in 77.1%, Testing in 60.5%, and Security in only 8.7%." Structure: "Overview / Commands / Conventions / Boundaries / Quality gates / Ask first / Never / References." "AGENTS.md should warn agents about high-cost mistakes, but it should not be your only control... enforcement through hooks, permissions, CI, branch protection, deny lists, secret scanning, and code review."
- Context: For Godot: pin engine version ("Godot 4.5, GDScript only, no Godot 3 APIs"), exact test command (`godot --headless -s addons/gut/gut_cmdln.gd ...`), naming conventions, and NEVER rules (don't touch `addons/`, don't edit .tscn by hand unless asked).
- Confidence: High (cross-tool convergence + empirical study).

### Tier (d) — Full feature implementation, human edits
**[E27] Claude-Code-Game-Studios: 49-agent game-dev studio scaffold whose default protocol is explicitly collaborative, not autonomous — Ask → Present options → You decide → Draft → Approve.**
- Source: GitHub — Donchitos/Claude-Code-Game-Studios
- URL: https://github.com/Donchitos/Claude-Code-Game-Studios
- Date: 2026-10-08
- Excerpt: "This is not an auto-pilot system. Every agent follows a strict collaboration protocol: 1. Ask — agents ask questions before proposing solutions 2. Present options — agents show 2-4 options with pros/cons 3. You decide — the user always makes the call 4. Draft — agents show work before finalizing 5. Approve — nothing gets written without your sign-off."
- Context: Godot-oriented project skeleton (src/, assets/, design/, tests/ with playtest suites, prototypes/ isolated from src/). Existence proof that mature human-in-the-loop game-dev scaffolding on Claude Code is a solved, cloneable pattern.
- Confidence: Medium-High (primary repo; adoption unverified).

**[E28] Concrete tier-(d) case: Isaac Dedini built a card-game UI entirely through Claude Code, opening the Godot editor once, using a custom test runner that let Claude compare screenshots against intended UI.**
- Source: ziva.sh best-ai-coding-assistant-for-godot (citing Dedini's writeup)
- URL: https://ziva.sh/blogs/best-ai-coding-assistant-for-godot
- Date: 2026-09-19
- Excerpt: "Isaac Dedini built his card-game UI entirely through Claude Code, opening the Godot editor only once. His custom test runner let Claude compare screenshots against the intended UI."
- Context: Directly on-genre (card game UI in Godot). The transferable element is not the agent but the VERIFICATION LOOP: deterministic screenshot comparison + headless test runs give the agent a target to iterate against (matches Anthropic's own "clear target" guidance and GameDevBench's +11pt visual-feedback finding).
- Confidence: Medium (secondhand anecdote, but corroborated by benchmark evidence).

**[E29] UE5 indie case: Blueprint→C++ migration via Cursor, 90 minutes vs a full day by hand, with human review and paste-back-error iteration.**
- Source: Althera Games blog, "AI Game Development 2026: Tools, Agents & UE5 Workflows"
- URL: https://altheragames.com/en/blog/ai-game-development-2026
- Date: 2026-05-14
- Excerpt: "We pasted the graph (using UE5's Copy Nodes as text feature) into Cursor and asked it to translate the structure into a C++ UCraftingComponent. The first pass had three compile errors and one logic bug, all of which Cursor corrected when we pasted the build output back. Total time, including human review: about 90 minutes. The same migration done by hand would have taken a full day."
- Context: Studio's actual stack: Cursor daily driver for C++, Copilot for inline completions, chat surfaces for architecture questions — a three-tier combination in production. "AI is the accelerant on that path, not the reason for it."
- Confidence: Medium (studio devlog, self-reported but specific).

**[E30] Testing infrastructure for AI-written Godot code: GUT (Godot Unit Test) + gdtoolkit (gdlint/gdformat) + coverage tooling + headless CI.**
- Sources: mansyar/gd-tools repo; agentrulegen Godot template
- URLs: https://github.com/mansyar/gd-tools ; https://agentrulegen.com/templates/godot-gdscript
- Date: 2026
- Excerpt: "Use GUT (Godot Unit Testing) for unit tests on pure GDScript logic: parsers, state machines, utilities... Use `--headless --script test_runner.gd` in CI for automated test runs... Export for testing early — editor behavior can differ from exported builds."
- Context: A deckbuilder is unusually testable: card effects, damage math, relic interactions, RNG-seeded run generation are pure logic — exactly what GUT covers deterministically and what GameDevBench used for verification. Put the test command in AGENTS.md so the agent self-verifies.
- Confidence: High (primary repos).

---

## Section 4 — Risks

**[E31] Code quality/technical debt: GitClear's 211M-line analysis — copy-pasted code rose 8.3%→12.3% (2020→2024), refactored code fell 24.1%→9.5%, clones ~4×, churn up.**
- Source: tsukumo.ch summarizing GitClear "AI Copilot Code Quality 2025"
- URL: https://tsukumo.ch/blog/does-ai-hurt-code-quality
- Date: 2026-08-14
- Excerpt: "Copy-pasted lines rose from 8.3% of changes (2020) to 12.3% (2024)... Refactored ('moved') lines fell from 24.1% to 9.5%... code clones grew roughly fourfold... They measure what teams do once AI makes producing code nearly free. They paste more and consolidate less."
- Context: The debt mechanism is behavioral, not intrinsic: when generation is free, consolidation discipline must be imposed (scheduled refactors, duplication checks, code-review gates). For a 1–3 person team with no other reviewers, this is THE main long-term risk.
- Confidence: High (large-scale primary data).

**[E32] Licensing/IP: Doe v. GitHub at the 9th Circuit (oral arguments Feb 11, 2026) — whether DMCA §1202(b) requires identical copies will define AI code copyright risk; audit AI output at snippet level.**
- Source: patentailab.com analysis
- URL: https://patentailab.com/doe-v-github-lawsuit-explained-ai-copyright-rules/
- Date: 2026-08-04
- Excerpt: "Doe v. GitHub is now at the 9th Circuit, with oral arguments held February 11, 2026, over whether DMCA Section 1202(b) requires identical copies for liability... Open source compliance audits must now explicitly include AI-generated code, with tools like FOSSA and SCANOSS scanning at the snippet level for license conflicts... The real risk is not that AI writes code. The risk is that it writes code with no legal memory."
- Context: For a commercial indie game: enable the tool's "block suggestions matching public code" filter (Copilot) or equivalent, avoid pasting GPL/AGPL code into prompts, and keep provenance notes. Risk is low but nonzero and unresolved.
- Confidence: Medium-High (litigation facts verifiable; risk magnitude uncertain).

**[E33] Copyright ownership: human authorship required (Thaler v. Perlmutter, D.C. Cir. 2025); prompts alone insufficient; human edits/arrangement protectable case-by-case.**
- Source: gamegrowthadvisor.com (20-yr games dealmaker); blog.promise.legal
- URLs: https://gamegrowthadvisor.com/blog/2026-10-06-ai-generated-game-content-copyright-disclosure-risk-2026/ ; https://blog.promise.legal/ai-game-assets-copyright-steam-disclosure-2026/
- Date: Jul–Oct 2026
- Excerpt: "A studio can only copyright the human-authored parts of AI-generated game content... the U.S. Copyright Office considers prompts alone insufficient. Human edits, human-made inputs and the selection and arrangement of AI outputs can still be protected, case by case."
- Context: Mostly affects art/music/narrative; code copyright is rarely enforced asset-by-asset, but the same principle: human modification = protectable contribution. Document your editing process (git history does this automatically — another reason for commit-per-AI-change).
- Confidence: Medium-High (consistent legal commentary; not legal advice).

**[E34] Steam disclosure (Jan 2026 rewrite): AI coding assistants explicitly EXEMPT; disclose only player-facing AI content (pre-generated art/text/audio, or live runtime generation with guardrails).**
- Sources: strayspark.studio guides; tech-insider.org; legalmoveslawfirm.com
- URLs: https://www.strayspark.studio/blog/steam-ai-disclosure-rules-2026-indie-developer-guide ; https://legalmoveslawfirm.com/steam-ai-policy/
- Date: Jan–Mar 2026
- Excerpt: "Valve clarified in January 2026 that developers do not need to disclose AI-powered tools used only for workflow efficiency, but they do need to disclose AI-generated content that appears in the game, marketing assets, or runtime experience." Valve: "many modern game development environments have AI powered tools built into them. Efficiency gains through the use of these tools is not the focus of this section."
- Context: Using Claude Code/Cursor on your deckbuilder's GDScript requires NO Steam disclosure. AI-generated card art or text on the store page DOES. ~1 in 3 new releases disclosed AI by mid-2026 — disclosure is mainstream, not stigmatizing, if specific.
- Confidence: High (multiple independent confirmations of Valve's January 2026 policy).

**[E35] Skill atrophy: documented mechanism (Anthropic 2026 RCT: AI-assisted devs scored 17% lower on comprehension tests; 24% of juniors reportedly can't code without AI); mitigation = deliberate unplugged practice.**
- Sources: explainx.ai; reptile.haus
- URLs: https://explainx.ai/blog/ai-driven-de-skilling-developers-2026 ; https://reptile.haus/journal/ai-deskilling-trap-developers-losing-edge-2026/
- Date: May–Sep 2026
- Excerpt: "Anthropic's 2026 RCT found AI-assisted developers scored 17% lower on comprehension tests... A junior developer pastes an error into Claude without reading it. The fix appears in seconds. The bug is gone. So is the learning opportunity." And: "senior engineers admitting they could no longer write a database query from scratch without reaching for Copilot... mirrors 'automation complacency' in aviation."
- Context: For a senior dev the risk profile inverts: the danger isn't failing to learn, it's losing fluency in YOUR OWN codebase ("61.3% want to fully understand their own code" [E5]). Mitigations: write the core architecture yourself (card DSL, run generator), read every diff, periodically debug without the agent.
- Confidence: Medium (real studies cited but blog-level reporting; effect direction consistent with METR perception gap).

**[E36] Security posture for agentic tools: deny/ask/allow permission rules, PreToolUse hooks, scoped MCP, treat agent output as ordinary code needing ownership + testing.**
- Source: General Analysis, "Anthropic Claude Code Security Best Practices"
- URL: https://generalanalysis.com/guides/anthropic-claude-code-security-best-practices
- Date: 2026-05-20
- Excerpt: "Deny rules should handle secrets and dangerous commands. Ask rules should handle privileged effects. Allow rules should cover routine low-risk development commands... Reviewers should treat agent-generated changes as ordinary code that still needs ownership and testing."
- Context: Practical config for a solo dev: allowlist test/lint/build commands, ask-first for git push/destructive ops, deny secret files; project-scoped `.mcp.json` deserves review since it travels with the repo.
- Confidence: High (aligned with Anthropic docs).

---

## Section 5 — Practical Indie Stacks (2025–2026)

**[E37] Godot indie's actual decision framework: agent-in-editor vs MCP bridge vs external editor, chosen by "do I want AI to act in the editor or answer questions", single-tool vs external client, and free/subscription.**
- Source: viblo.asia (2-year Godot dev, 11 plugins compared; same article syndicated in Korean on velog)
- URL: https://viblo.asia/p/so-sanh-11-plugin-ai-cho-godot-nam-2026-bNVQGormJvR
- Date: 2026-07-29
- Excerpt: "If starting fresh in 2026 and wanting truly free, I'd pick AI Assistant Hub + Ollama for chat tasks and Godot AI MCP + my existing Claude Code subscription for agent tasks. Two free tools, ~30 minutes of setup, a working workflow... For commercial work, the time saved by a managed agent (with frontier models like Claude Opus or GPT-5) pays for itself. The break-even is around 5-10 hours of use per week." Warning: "An agent with a 50-tool limit can focus better than one with 162 options and get distracted."
- Confidence: Medium (practitioner blog, non-English, but detailed and consistent with E16).

**[E38] Common senior-dev combo: Cursor as daily IDE + Claude Code as long-task agent; or terminal-native Claude Code alone.**
- Source: futurepicker.com tool comparison FAQ
- URL: https://futurepicker.com/cursor-vs-github-copilot-vs-windsurf-vs-claude-code-2026/
- Date: 2026-08-29
- Excerpt: "Many senior engineers use Cursor and Claude Code simultaneously. Cursor as the daily IDE, Claude Code as the long-task agent. This combination covers most scenarios."
- Confidence: Medium.

**[E39] Hobbyist existence proof: AI-assisted FPS in Godot — Claude for coding/iteration + Blender for custom 3D assets; "requires design, testing, and creative decision-making."**
- Source: LinkedIn devlog #2, Syed Athar Shah
- URL: https://www.linkedin.com/posts/syed-athar-shah_gamedevelopment-godot-claudeai-activity-7483748892648501249-RSyY
- Date: 2026-07-17
- Excerpt: "developed using an AI-assisted workflow with Claude for coding and iteration, Godot Engine for development, and Blender for creating custom 3D assets. It's a great example of how AI can accelerate game development while still requiring design, testing, and creative decision-making."
- Confidence: Medium (self-reported devlog).

**[E40] Godot-community Copilot plugin puts ghost-text completions for .gd/.cs/.glsl inside Godot's own script editor (free plugin + Copilot Free/$10).**
- Source: ziva.sh best-ai-tools table
- URL: https://ziva.sh/blogs/best-ai-tools-for-godot-game-engine
- Date: Sep 2026
- Excerpt: "The Copilot plugin by lrdcxdes (Asset Library 4800, MIT, version 2.1.0 from February 2026, README for Godot 4.6) puts Copilot ghost text into Godot's own script editor for .gd, .cs and .glsl... Completions only: no scene, no errors, no agent."
- Context: 63.2% of Godot Community Poll 2026 respondents mainly use Godot's built-in editor — so in-editor completions meet most Godot devs where they live.
- Confidence: Medium-High.

---

## Synthesis — Recommended Tiered AI-Augmentation Workflow

**For:** a senior engineer (math/ML background) building an anime-style roguelike deckbuilder, solo or 1–3 people, targeting Godot 4.x (recommended engine for this genre/team size; the same pattern transfers to Unity).

### The evidence-based operating model

1. **Expect the METR trap, not the vendor dream.** On your own greenfield codebase, agents will feel faster than they are. METR showed devs believing +20% while measuring −19% [E1], and even 2026 tools can't be cleanly measured [E2]. Budget ~25% of AI-touching time for verification [E11] and measure your own cycle time monthly (task → merged, tested code). If a task class doesn't beat hand-writing after a fair trial, demote it a tier.

2. **Match tier to task verifiability, not task size.** Agents are strongest where a deterministic target exists (tests, screenshots, headless runs) [E19, E23, E28] and weakest on visual/taste work (2D graphics 33%, UI 32% on GameDevBench) [E19]. A deckbuilder is a best-case genre: card effects, combat math, relic synergies, seeded run generation are pure, testable logic.

### Recommended tier assignment

| Tier | Use for | Don't use for | Guardrails |
|---|---|---|---|
| (a) Browser Q&A | Architecture tradeoffs, balancing math (card-pool statistics, RNG design), engine gotchas, design rubber-ducking | Anything pasted into the repo unreviewed | Zero repo access = zero review burden; still verify engine-version claims (Godot 3 vs 4 syntax drift [E21]) |
| (b) CLI boilerplate (Aider / Claude Code) | Card/relic data schemas, save-system serialization, enum/event definitions, GUT test scaffolding, localization tables | Core game-feel code, shaders, UI polish | Git-native commits = review every diff [E24]; run `gdlint` + `godot --headless --check-only` in the loop [E21, E30] |
| (c) Agent implements YOUR pre-designed architecture | Card-effect DSL interpreter, combat state machine, seeded run generator, deck/reward systems | Anything you couldn't review line-by-line | Spec-first: write spec.md (behavior, edge cases, interfaces) → agent writes failing tests → you commit tests → agent implements → agent must not modify tests [E23, E25]; consider Spec Kit scaffold if process discipline slips [E25] |
| (d) Full feature with human edit pass | Vertical-slice features behind your review: e.g., a new card battle screen, with screenshot-diff test runner as the agent's target [E28] | Whole-game generation (best agents top out ~41% end-to-end [E20]); art-direction, balance tuning, game feel | Approval protocol: Ask → Options → You decide → Draft → Approve [E27]; checkpoint before agent runs, kill bad trajectories early [E23] |

### Concrete tool stack (~$20–120/mo)

- **Primary agent:** Claude Code (Pro $20/mo; Max 5x ~$100/mo when daily-driving [E8]) — top-tier on both Terminal-Bench (89.1% [E6]) and GameDevBench (67.3% [E19]); strongest instruction-following for spec-driven work [per E25 comparisons]. Alternative/co-pilot: Codex CLI (ChatGPT Plus $20/mo) — leads Terminal-Bench at 89.5% and GameDevBench with GPT-6.1 Sol at ~70% [E6, E19]. Pick one; both are Apache/proprietary CLI peers.
- **Editor bridge:** Coding-Solo/godot-mcp (MIT, 5.7k★) or hi-godot/godot-ai (46 tools) so the agent can read the scene tree, editor errors, run the game, and screenshot the viewport [E16] — visual feedback is worth ~+11 points of task success [E19]. If you prefer in-editor: Ziva Hobby (free with your own Claude/Code subscription) or AI Assistant Hub (MIT) [E16, E37].
- **Autocomplete:** community Copilot plugin inside Godot's script editor (free tier suffices) [E40] — 63% of Godot devs never leave the built-in editor [E40].
- **Boilerplate/git-auditable edits:** Aider (free, BYOK) if you want a second, commit-per-edit channel [E9, E24].
- **Verification layer (non-negotiable):** GUT for unit tests on pure logic (parsers, state machines, combat math) + gdtoolkit (gdlint/gdformat) + `godot --headless` CI runs [E30]; a screenshot-diff harness for card/UI scenes [E28]; property-based tests on the run generator (seeded RNG invariants: determinism, reachability, no-softlock) — the Kiro/PBT pattern applies naturally to roguelike generation [E25].
- **Context engineering:** root `AGENTS.md` (<200 lines, importing into a thin CLAUDE.md [E26]) stating: Godot version (e.g., 4.5), GDScript-only, no Godot 3 APIs, exact test/lint/headless commands, architecture map (autoloads, event bus, card DSL location), Ask-first list (scene file edits, dependency additions), Never list (touch `addons/`, commit secrets, modify tests while implementing). Layer per-directory files for `cards/`, `ui/`, `tests/` [E26].

### Risk guardrails (from Section 4 evidence)

- **Quality debt:** GitClear shows the failure mode is behavioral — paste more, consolidate less [E31]. Counter: scheduled weekly "consolidation pass" (agent-assisted refactor review), duplication checks, and a hard rule that AI-written code gets the same review standard as a junior hire's PR [E11, E12, E36].
- **IP/licensing:** Keep provenance via git history (human edits = protectable authorship [E33]); don't paste copyleft code into prompts; enable public-code-match blocking where available; Doe v. GitHub (9th Cir., argued Feb 2026) leaves snippet-level risk unresolved [E32].
- **Steam:** AI coding assistance needs NO disclosure under Valve's Jan 2026 rules; AI-generated art/text/audio that ships DOES [E34]. For an anime-style deckbuilder, art is the player-facing flashpoint — disclose clearly if any shipped art is AI-generated.
- **Skill atrophy:** Write the core architecture yourself (tier (a)/(c) boundary is YOUR design), read every diff, and periodically debug without the agent — comprehension of your own codebase is the asset that survives tool churn [E35, E5].
- **Security:** allowlist safe commands, ask-first for destructive/git ops, deny secrets; treat `.mcp.json` as code [E36]; static analysis on anything network-facing [E10].

### Bottom line
For this user and genre, the evidence supports an aggressive but gated posture: tier (c) as the default working mode (you architect + spec; agent implements + self-verifies against tests/screenshots; you review every diff), tier (b) for boilerplate, tier (a) for thinking, tier (d) only for well-instrumented features. The tool stack is cheap (<$120/mo), the genre is unusually agent-friendly (deterministic, testable logic core), and the dominant risks — review overhead, consolidation debt, version-confused GDScript — all have known, mechanical mitigations.

---

## Source List

[^1^] Becker et al. (METR), Measuring the Impact of Early-2025 AI on Experienced OSS Developer Productivity — https://arxiv.org/pdf/2507.09089
[^2^] METR 2026 follow-up coverage — https://bigideasdb.com/vibe-coding-statistics-2026 ; https://arxiv.org/html/2606.20882v1
[^3^] The Productivity-Reliability Paradox (arXiv 2605.01160) — https://arxiv.org/html/2605.01160v1
[^4^] Uvik Software, AI-Augmented Software Engineering — https://uvik.net/services/ai-augmented-software-development/
[^5^] Stack Overflow 2025 survey analyses — https://interclypse.com/happenings/the-ai-trust-gap-what-developers-actually-believe-about-ai-code ; https://www.saaswhizz.com/ai-coding-tools-for-developers-10-best-picks-and-hidden-risks/
[^6^] Morph, AI Coding Agent 2026 rankings — https://www.morphllm.com/ai-coding-agent
[^7^] PromptQuorum, Cursor vs Windsurf vs Copilot vs Cline — https://www.promptquorum.com/power-local-llm/cursor-vs-windsurf-vs-copilot-cline
[^8^] Claude Code pricing 2026 — https://getcreatr.com/claude-code-pricing-2026 ; https://blog.reviewaitool.com/2026/09/07/claude-code-pricing-2026/
[^9^] Tooliverse, Aider Review 2026 — https://tooliverse.ai/tools/aider
[^10^] Veracode 2026 GenAI Code Security Report (via SaasWhizz) — https://www.saaswhizz.com/ai-coding-tools-for-developers-10-best-picks-and-hidden-risks/
[^11^] Sonar 2026 State of Code Developer Survey — https://www.sonarsource.com/blog/state-of-code-developer-survey-report-the-current-reality-of-ai-coding/ ; https://thenewstack.io/agentic-ai-verification-impact/
[^12^] CodeRabbit AI defect analysis (via tech-insider.org) — https://tech-insider.org/ie/ai-code-quality-crisis-2026/
[^13^] AI-generated code share 2026 (JetBrains survey summary; Anthropic telemetry) — https://fluryjanis.github.io/frog1230.github.io/blog/What-Percentage-of-Software-Is-AI-Generated-in-2026.html ; https://github.com/godfaddaai/multiplayer-ai/blob/main/docs/MARKET-THESIS.md
[^14^] IvanMurzak/Unity-MCP — https://github.com/ivanmurzak/unity-mcp ; CoderGamester/mcp-unity — https://dev.co/ai/mcp/mcp-unity
[^15^] happymanic.com Game Dev MCP Guide (official Unity MCP) — https://happymanic.com/gamedev/mcp/
[^16^] Ziva.sh, Best AI Tools for Godot 2026 / AI copilot inside Godot — https://ziva.sh/blogs/best-ai-tools-for-godot-game-engine ; https://ziva.sh/blogs/ai-copilot-inside-godot-editor
[^17^] MindStudio, Claude + Blender MCP real-world performance — https://www.mindstudio.ai/blog/claude-blender-mcp-real-world-performance
[^18^] clskillshub, Claude + Blender workflow — https://clskillshub.com/blog/claude-blender-3d-modeling-workflow
[^19^] GameDevBench — https://arxiv.org/html/2602.11103v1 ; https://waynchi.github.io/gamedevbench/ ; https://benchlm.ai/benchmarks/gamedevbench
[^20^] awesome-game-gen (GameCraft-Bench, GBQA) — https://github.com/Scriptwonder/awesome-game-gen
[^21^] Ziva.sh, Best AI Coding Assistant for Godot — https://ziva.sh/blogs/best-ai-coding-assistant-for-godot
[^22^] viblo.asia, 11 Godot AI plugins 2026 — https://viblo.asia/p/so-sanh-11-plugin-ai-cho-godot-nam-2026-bNVQGormJvR
[^23^] Anthropic, Claude Code Best Practices — https://www.anthropic.com/engineering/claude-code-best-practices (archive: https://www.slideshare.net/slideshow/claude-code-best-practices-_-anthropic-pdf/283584350)
[^24^] AGENTS.md best practices — https://agenhood.dev/blog/agents-md-best-practices ; https://kingy.ai/blog/the-definitive-guide-to-agents-md-what-it-is-how-to-use-it-and-why-it-matters/
[^25^] Spec-driven development — https://vibecoding.app/blog/spec-kit-review ; https://vibecoding.app/blog/kiro-review ; https://www.braiviq.com/playbook/spec-driven-development-2026-write-the-spec-not-the-prompt-ai-coding-agents-playbook ; https://www.shiplight.ai/blog/what-is-spec-driven-development
[^26^] Donchitos/Claude-Code-Game-Studios — https://github.com/Donchitos/Claude-Code-Game-Studios
[^27^] Althera Games, AI Game Development 2026 (UE5 case) — https://altheragames.com/en/blog/ai-game-development-2026
[^28^] GUT / gd-tools / Godot testing — https://github.com/mansyar/gd-tools ; https://agentrulegen.com/templates/godot-gdscript
[^29^] GitClear code-quality analysis — https://tsukumo.ch/blog/does-ai-hurt-code-quality
[^30^] Doe v. GitHub status 2026 — https://patentailab.com/doe-v-github-lawsuit-explained-ai-copyright-rules/
[^31^] AI game content copyright — https://gamegrowthadvisor.com/blog/2026-10-06-ai-generated-game-content-copyright-disclosure-risk-2026/ ; https://blog.promise.legal/ai-game-assets-copyright-steam-disclosure-2026/
[^32^] Steam AI disclosure 2026 — https://www.strayspark.studio/blog/steam-ai-disclosure-rules-2026-indie-developer-guide ; https://legalmoveslawfirm.com/steam-ai-policy/
[^33^] AI de-skilling — https://explainx.ai/blog/ai-driven-de-skilling-developers-2026 ; https://reptile.haus/journal/ai-deskilling-trap-developers-losing-edge-2026/
[^34^] General Analysis, Claude Code Security Best Practices — https://generalanalysis.com/guides/anthropic-claude-code-security-best-practices
[^35^] futurepicker, 2026 tool comparison — https://futurepicker.com/cursor-vs-github-copilot-vs-windsurf-vs-claude-code-2026/
[^36^] LinkedIn devlog, AI-assisted Godot FPS — https://www.linkedin.com/posts/syed-athar-shah_gamedevelopment-godot-claudeai-activity-7483748892648501249-RSyY
