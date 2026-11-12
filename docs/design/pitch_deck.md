# Pitch Deck: Project Rogue Play

*High-level overview, market positioning, and commercial strategy for Project Rogue Play, derived from [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md).*

---

## 1. Executive Summary

**Project Rogue Play** is an anime roguelike deckbuilder for desktop (Steam) first. It solves the genre's saturation problem by pairing deep tactical combat—centered on a dynamic **stance-weaving duelist**—with an **adult content gameplay mechanic** (the Allure meter) integrated directly into the core battle loop.

---

## 2. Market Opportunity

- **Genre Saturation:** Over 300 deckbuilders shipped in 2026 alone; the median title receives fewer than 60 reviews. Clones lacking a distinct mechanical or thematic identity struggle for visibility.
- **Underserved Niche:** High commercial demand exists for anime-aesthetic roguelikes, yet adult-themed titles rarely feature rigorous, competitive deckbuilder mechanics.
- **The Solution:** A high-skill, deterministic deckbuilder for Steam/PC, with adult content as a gameplay mechanic. Explicit content is part of the base game and may affect play (owner, 2026-11-12). There is no separate Adults-Only DLC.

---

## 3. Product Pillars & Unique Hooks

1. **Stance-Weaving Duelist (Hook c):** Every card has two faces. Stances switch tactical priorities instantly without inflating deck draw pools.
2. **Adult Content as a Mechanic (Hook f):** The Allure meter (0–10) alters combat outcomes and character states dynamically.
3. **One game (owner, 2026-11-12):** Explicit adult content is in the Steam/PC base game and may affect gameplay. The earlier split, a suggestive base plus a separate Steam AO DLC that did not change balance, is superseded.
4. **Data-Driven & Deterministic:** C++20 simulation core running high-throughput bots (≥1,000 games/min) ensures competitive balance.

---

## 4. Production & Team

- **Team:** Lean, focused team of two: **U** (lead, rules, ML research, art practice; 10–15 h/week) and **P2** (second programmer; ≤10 h/week).
- **Budget:** Highly capital-efficient: €100–500/month cap.
- **Engine & Tools:** Godot 4.7.2 + C++20 via GDExtension, CMake, Krita.

---

## 5. Milestone Gates & Commercial Roadmap

| Milestone | Target Horizon | Core Gate |
| --- | --- | --- |
| Gate G1 | Month 1, Week 1 | Paper prototypes playable, C++ skeleton & Godot CI green |
| Gate G2 | Month 1, Week 2 | Headless `rp_sim` achieves ≥1,000 games/min with cross-machine determinism |
| Gate G3 | Month 1, Week 3 | Digital prototypes playable; EXP-001 balance experiment passes |
| Gate G4 | Month 1, Week 4 | Adult playtest evaluation (≥4/5 replay intent; hook clarity) |
| Vertical Slice | Months 5–8 | 1 playable character, 1 act, ~25 cards, Steam store page opens |
| Steam Demo | Months 9–12 | English-only public demo, Next Fest entry, wishlist validation |
| Commercial Launch | Post-Demo | Steam release with Simplified Chinese, Korean, and Japanese localizations |
