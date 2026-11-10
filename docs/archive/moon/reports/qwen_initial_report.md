MASTER STRATEGIC BLUEPRINT & TECHNICAL REPORT
Project: Anime-Style Roguelike Deckbuilder (Cross-Platform, Hybrid SFW/NSFW)
Document Version: 2.0 (Comprehensive Synthesis)  
Target Team Size: 1-3 Personnel  
Core Philosophy: Algorithmic Precision, Centaur Creativity, and Sovereign Distribution.

📑 TABLE OF CONTENTS
Executive Summary & Strategic Vision
Market Intelligence & Commercial Economics
Business, Legal & DTC Infrastructure
Technical Architecture & Engine Selection
Game Design: Mathematical & ML Optimization
The "Centaur" Art Pipeline & MCP Integration
Marketing, Community & Launch Strategy
Development Roadmap & Operations
Risk Matrix & Contingency Planning

EXECUTIVE SUMMARY & STRATEGIC VISION

This document outlines the comprehensive strategy for developing a cross-platform (PC-first, Mobile-second) anime-style roguelike deckbuilder. The project leverages the founder's expertise in mathematical optimization and machine learning to create a deeply balanced, mechanically rich experience.

Crucially, the project departs from industry norms in three ways:

The "Centaur" Art Pipeline: Utilizing Model Context Protocol (MCP) to integrate LLMs directly into Krita and Blender. This is not a "prompt-and-generate" workflow; it is a collaborative, pedagogical environment where AI acts as an intelligent assistant to help the developer learn and execute traditional digital anime art.

Algorithmic Game Design: Replacing "gut-feeling" balancing with Markov Decision Processes (MDPs), Reinforcement Learning (RL) for Dynamic Difficulty Adjustment (DDA), and automated ML playtesting.

Sovereign Distribution: Treating Steam strictly as a top-of-funnel discovery engine. The core business, community, and high-margin NSFW monetization are routed through Direct-to-Consumer (DTC) channels (Patreon, self-hosted Stoat) to immunize the project against platform de-platforming and policy shifts.

MARKET INTELLIGENCE & COMMERCIAL ECONOMICS

2.1 The Roguelike Deckbuilder Landscape

The genre is highly lucrative but suffers from a "power law" distribution of success.

Revenue Potential: The roguelike genre generates ~$400M+ annually on Steam. Breakout hits (e.g., Slay the Spire, Balatro, Monster Train) generate tens of millions.

The Survival Curve: Data from a 2024/2025 cohort of 245 deckbuilders shows:
  - 78.4% reach 10 reviews (Initial traction)
  - 38.0% reach 100 reviews (Moderate success)
  - Only 7.8% reach 1,000 reviews (The threshold for ~$150k gross revenue)

Strategic Implication: You cannot rely on organic Steam discovery alone. The game must have a distinct thematic hook (anime + NSFW cosmetics) and a massive pre-launch wishlist campaign to survive the initial algorithmic filter.

2.2 The Adult/Anime Niche Advantage

High Median Revenue: While adult games may have lower average revenue due to outliers, their median revenue significantly outperforms the general indie market. The audience is highly engaged and accustomed to recurring micro-transactions (Patreon).

The "Cosmetic NSFW" Model: By keeping core gameplay SFW, you maintain access to Steam's massive user base and streamer-friendly marketing. NSFW elements (character skins, alternate death animations, CG galleries) are packaged as a separate DLC or patch, capturing the high-LTV (Lifetime Value) segment without alienating the mainstream.

2.3 Pricing & Monetization Strategy

Base Game Price: $14.99 - $19.99. Data shows this tier yields the highest conversion to 1,000+ reviews. Avoid $9.99, which signals "mobile port" or "low effort" to PC gamers.

Regional Pricing: Mandatory. Use Steam's recommended regional pricing. Failing to do so results in massive piracy in regions like Brazil, Russia, and Southeast Asia.

DTC Upsell: The NSFW cosmetic patch/DLC should be priced at $5-$10 on DTC platforms, or bundled into Patreon tiers.

BUSINESS, LEGAL & DTC INFRASTRUCTURE

Operating a hybrid SFW/NSFW game requires a fortress-like corporate and financial structure.

3.1 Corporate Structure & Liability

Entity: Form an LLC (Limited Liability Company) immediately. Do not operate as a sole proprietor. The adult industry attracts chargebacks, copyright trolls, and payment freezes. An LLC protects personal assets.

IP Assignment: All code, art, and AI-generated assets must be formally assigned to the LLC via an IP Assignment Agreement.

3.2 Financial Infrastructure (High-Risk Processing)

Mainstream processors (Stripe, PayPal) will ban you upon detecting NSFW content.

Primary DTC Gateway: Use specialized high-risk processors: Segpay, CCBill, or Epoch.

Cost Reality: Expect 8-12% transaction fees. More importantly, expect a Rolling Reserve (5-10% of your revenue held for 90-180 days to cover chargebacks). You must maintain a 3-month cash runway to survive this cash-flow delay.

Crypto Integration: Integrate a crypto gateway (e.g., CoinPayments, BTCPay Server) for the DTC store to bypass traditional banking friction and capture the crypto-native anime/gaming demographic.

3.3 Age Verification & Compliance

Legal Mandate: The UK Online Safety Act, EU DSA, and various US state laws require strict age verification for NSFW content.

Implementation: Do not use a simple "I am 18" checkbox. Integrate a third-party age verification API (e.g., Veratad, Yoti, or AgeChecked) for the DTC storefront. For the in-game patch download, require a verified Patreon/SubscribeStar login.

3.4 The "Steam Patch" Technical Loophole

To keep the game on Steam while offering NSFW content:

The Steam build is 100% SFW.
In the game's main menu, include a button: "Download Community Content".
This button triggers a background download of a .pck (Godot pack file) or .zip from your DTC server.
The game's asset loader checks for this external file. If present, it overrides the SFW textures with the NSFW textures.

Note: Never mention "NSFW" or "Adult" in the Steam store description. Use terms like "Community Patch", "Uncensored Mode", or "Alternative Costumes".

TECHNICAL ARCHITECTURE & ENGINE SELECTION

4.1 Engine: Godot 4.x with C# (.NET)

Why Godot? MIT License (zero royalties). First-class 2D support (pixel-perfect coordinates, unlike Unity's 3D-to-2D projection). Lightweight and fast iteration.

Why C#? As a Computer Scientist, C# provides strict typing, advanced data structures, and seamless integration with the .NET ecosystem. Crucially, it allows native integration with ONNX Runtime for in-game ML inference.

Architecture Pattern: Use an Entity-Component-System (ECS) or a highly modular Signal-based architecture. Roguelikes require complex state management; decoupling the card logic from the UI and animation systems is vital.

4.2 Machine Learning Inference in Godot

Running heavy ML models in-engine will kill mobile performance.

Training (Offline): Train RL agents and balancing models in Python (PyTorch/JAX) on a beefy GPU.

Export: Export the trained models to ONNX format.

Inference (In-Game): Use Microsoft.ML.OnnxRuntime via C# in Godot. This allows you to run lightweight inference (e.g., DDA difficulty adjustments, enemy AI decision making) at 60fps without external server calls.

4.3 Cross-Platform & Cloud Save Architecture

Input Abstraction: Build a robust InputManager that maps logical actions (PlayCard, EndTurn) to physical inputs. Mobile requires virtual joysticks, tap-to-drag for cards, and pinch-to-zoom for the board.

Cloud Saves: Steam Cloud only works on Steam. For cross-platform (PC  Mobile), build a lightweight backend.
  - Stack: FastAPI (Python) + PostgreSQL + Redis.
  - Auth: Use a unified identity provider (e.g., Auth0 or Firebase Auth) that links Steam IDs, Apple IDs, and Google accounts to a single internal user_uuid.
  - Save Sync: Store save files as JSON blobs in an S3-compatible bucket (e.g., Cloudflare R2). Implement conflict resolution (e.g., "Server wins" or "Merge based on highest run level").

GAME DESIGN: MATHEMATICAL & ML OPTIMIZATION

This is your unique competitive advantage. While competitors balance via "feel", you will balance via math.

5.1 Markov Chain Modeling for Deck Probabilities

Application: Calculate the exact probability of drawing a specific card or combo by Turn $X$.

Implementation: Model the deck as a hypergeometric distribution. Use this to mathematically tune "tutor" cards (cards that search your deck) and "draw" cards. If a card breaks the game, you can mathematically prove why (e.g., "This card increases the probability of a Turn 3 kill from 2% to 45%").

5.2 Reinforcement Learning for Dynamic Difficulty Adjustment (DDA)

The Problem: Roguelikes suffer from "snowballing" (getting too strong too fast) or "death spirals".

The Solution: Train a Proximal Policy Optimization (PPO) agent to play the game.

In-Game Execution: The RL agent evaluates the player's board state and win probability. If the player's win probability drops below 30%, the DDA system subtly buffs enemy drop rates or slightly nerfs enemy HP. If it exceeds 80%, it introduces a "curse" card into the player's deck. Keep the DDA invisible to the player to preserve the illusion of fair play.

5.3 Automated Playtesting via Monte Carlo Tree Search (MCTS)

Before releasing a new card or enemy, run 10,000 simulated battles using MCTS to find the optimal play for both sides.

Metric: Track the "Win Rate Variance". If a specific deck archetype has a 90% win rate against the final boss, the math will flag it for rebalancing before a human playtester even sees it.

THE "CENTAUR" ART PIPELINE & MCP INTEGRATION

Core Philosophy: You are learning to draw anime art. AI is not replacing you; it is your scaffolding, your underpainting, and your tutor. We use the Model Context Protocol (MCP) to give the LLM direct, programmatic control over Krita and Blender.

6.1 The MCP Architecture

MCP allows an LLM to call tools via a standardized JSON-RPC interface. We will build two custom MCP servers.

Krita MCP Server (Python)

Krita has a built-in Python scripting engine. The MCP server will act as a bridge.
python
Conceptual Krita MCP Server Implementation
from mcp.server import FastMCP
from krita import Krita

mcp = FastMCP("Krita-Centaur")

@mcp.tool()
def applycellshadingbase(layername: str, light_angle: float):
    """
    Analyzes the base color layer and generates a hard-edge anime shadow mask.
    Uses edge detection to find contours, then applies a multiply layer.
    """
    doc = Krita.instance().activeDocument()
    # 1. Get pixel data from layer
    # 2. Calculate shadow boundary based on light_angle
    # 3. Create new layer, set blend mode to Multiply
    # 4. Paint shadow mask using Krita's fill tool API
    return "Shading mask generated."

@mcp.tool()
def generateanatomyoverlay(character_pose: str):
    """
    Sends the current sketch to a local ControlNet (OpenPose) pipeline.
    Returns an overlay layer showing correct anime proportions and muscle structure
    for the user to trace/study.
    """
    # Implementation...
    pass

Blender MCP Server (Python)

Used for 3D block-ins, which are crucial for complex anime poses and perspective.

Tools: createanimelightingrig(), export2dprojectiontokrita(), generateturnaround_sheet().

6.2 The "Centaur" Workflow: Learning to Draw

How this pipeline specifically facilitates learning digital art:

3D Block-in (Blender): You pose a basic 3D mannequin in Blender. The LLM (via MCP) auto-generates the Python script to set up a 3-point anime lighting rig (Key, Rim, Fill). You render it.

Projection & Sketch (Krita): You import the render into Krita. You draw a rough, messy sketch over it. This trains your brain to translate 3D forms into 2D lines.

AI Lineart Refinement: You invoke the LLM via MCP to run a ControlNet (Lineart) pass on your sketch. The AI cleans up your lines. Crucial Step: You study the AI's corrections. Where did it fix your perspective? Where did it improve the flow of the hair? You then manually trace over the AI's output to build muscle memory.

AI as an Anatomy Tutor: If you struggle with hands or foreshortening, you use the generateanatomyoverlay MCP tool. The AI generates a structural overlay on your canvas. You turn off the 3D render, look only at the AI's structural overlay, and practice drawing the anatomy yourself.

Color & Shading: You lay down flat base colors. You invoke applycellshading_base. The AI calculates the shadow shapes. You then manually paint the highlights, rim lights, and ambient occlusion. You are learning how light interacts with form by refining the AI's mathematical calculation of it.

6.3 Asset Consistency Pipeline

To ensure the game doesn't look like a mishmash of AI generations:

Character LoRAs: Once a character design is finalized (via the Centaur workflow), train a dedicated LoRA (Low-Rank Adaptation) on 15-30 images of that character. This locks in their identity.

Style LoRA: Train a master Style LoRA on your specific anime aesthetic (e.g., a mix of Genshin Impact and Cyberpunk anime styles).

ControlNet is Mandatory: Never let the AI guess the pose. Always use OpenPose, Depth, or Lineart ControlNets to dictate the exact composition.

6.4 Copyright & IP Strategy

The "Human Authorship" Requirement: The US Copyright Office (USCO) states purely AI-generated art cannot be copyrighted. However, art with "sufficient human creative input" can.

Your Defense: The Centaur workflow is your legal shield. Keep all your 3D block-ins, your rough sketches, your manual paint-overs, and your layer histories. Document the process. You are not prompting; you are directing, refining, and painting over. This establishes you as the author, with AI as the tool (like using a airbrush or a 3D model).

MARKETING, COMMUNITY & LAUNCH STRATEGY

7.1 The "Owned Audience" Funnel

Steam wishlists are vanity metrics; DTC subscribers are your lifeline.

Discovery (Top of Funnel): Reddit (r/roguelikes, r/anime, r/gamedev), TikTok (devlogs showing the Centaur art pipeline), Twitter/X.

Conversion (Middle of Funnel): Drive traffic to the Steam Page (for wishlists) AND the Patreon/Stoat page. Offer a "Demo" on Steam, but offer "Behind the Scenes AI Art Tutorials" on Patreon.

Retention (Bottom of Funnel): The self-hosted Stoat community. This is where your whales live.

7.2 Community Infrastructure: Stoat

Why Stoat? Discord can ban you for NSFW discussions. Stoat is a self-hosted, open-source, Discord-like platform.

Setup: Host it on a Hetzner VPS ($5/mo). Use it for your core community. It signals to your audience that you value privacy and anti-censorship, which heavily aligns with the anime/NSFW demographic.

7.3 Steam Next Fest & Launch

Steam Next Fest: This is mandatory. You need a highly polished, 30-minute demo. Aim for 10,000+ wishlists before launch.

Launch Day: Activate the "Community Patch" button. Announce it on Stoat and Patreon. The initial surge of DTC sales + Steam wishlists converting will trigger the Steam algorithm.

DEVELOPMENT ROADMAP & OPERATIONS

Phase 1: Foundation & Pipeline (Months 1-3)

[ ] Form LLC, set up high-risk bank accounts.
[ ] Set up Godot 4 C# project architecture.
[ ] Develop Krita and Blender MCP servers (Proof of Concept).
[ ] Create the first Character LoRA and establish the Centaur art workflow.
[ ] Deploy Stoat instance and set up Patreon tiers.

Phase 2: Core Loop & Vertical Slice (Months 4-6)

[ ] Implement core card mechanics, deck math, and state machine.
[ ] Train the initial RL agent for DDA.
[ ] Create Vertical Slice: 1 Character, 15 cards, 1 Act, 3 Enemies. All art produced via Centaur pipeline.
[ ] Milestone: Launch Steam Page. Begin posting devlogs.

Phase 3: Content Expansion & Alpha (Months 7-10)

[ ] Expand to 3 Characters, 60+ cards, 3 Acts.
[ ] Implement the SFW/NSFW asset toggle and external .pck loader.
[ ] Integrate Cloud Save backend.
[ ] Milestone: Close Alpha on Stoat/Patreon. Gather telemetry data to tune the mathematical balance.

Phase 4: Steam Next Fest & Early Access (Months 11-13)

[ ] Polish the 30-minute demo for Steam Next Fest.
[ ] Execute marketing push. Target: 10,000 wishlists.
[ ] Milestone: Launch Early Access on Steam (SFW) + DTC (Full/NSFW).

Phase 5: Mobile Port & 1.0 Release (Months 14-18)

[ ] Adapt UI for touch. Optimize Godot mobile rendering.
[ ] Release on iOS/Android.
[ ] Milestone: Launch 1.0 Full Release.

RISK MATRIX & CONTINGENCY PLANNING

| Risk | Probability | Impact | Mitigation Strategy |
| :--- | :---: | :---: | :--- |
| Steam removes game or blocks NSFW patch. | Medium | High | The core game is 100% SFW and fully playable. NSFW is purely cosmetic. DTC channels hold the full version. |
| High-risk payment processor freezes funds. | High | Medium | Maintain a 3-month operating runway in a separate, clean bank account. Do not rely on monthly cash flow for survival. |
| Copyright strike on AI-generated assets. | Low | High | Strictly adhere to the Centaur workflow. Keep all raw sketches, 3D block-ins, and manual paint-overs. Document human creative input extensively. |
| Godot C# / Mobile performance issues. | Medium | Medium | Keep C# strictly for logic/math. Use native GDScript for heavy rendering/particles. Use Godot's mobile profiling tools early in Phase 5. |
| Game fails to reach 1,000 Steam reviews. | High | High | Pivot marketing entirely to DTC. A game with 200 Steam reviews can be highly profitable with 500 Patreon subs at $10/mo ($5k MRR). |
| AI Art Pipeline becomes too slow/complex. | Medium | Medium | Fallback to hiring a freelance anime artist for critical assets (main characters, key CGs) using the DTC revenue. Use AI only for backgrounds and minor assets. |

🏁 FINAL DIRECTIVES FOR THE FOUNDER

You are a Technical Art Director, not an "AI Prompter": The time you spend tweaking the MCP tools, studying the AI's lineart corrections, and manually painting over the AI's shading is your art education. Embrace the friction; it is where the learning happens.

Trust the Math: Your background in optimization and ML is your superpower. While other indie devs guess their balance, you will calculate it. Market this in your devlogs. Players love deep, mathematically sound roguelikes.

Protect the Moat: Every hour spent arguing with Steam support or worrying about Discord bans is an hour stolen from development. Build the Stoat instance. Own your audience. Platforms are toll roads; DTC is the destination.

This document is the master blueprint. Execute with precision.
