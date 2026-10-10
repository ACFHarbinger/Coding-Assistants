# Audio Design Document: Project Rogue Play

*Audio specifications and sound design direction for Project Rogue Play, derived from [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md).*

---

## 1. Audio Direction & Goals

**Project Rogue Play** prioritizes crisp, tactile soundscapes that enhance the physical sensation of tabletop card manipulation and heighten tension during high-stakes combat encounters.

### Core Objectives
1. **Tactile Feedback:** Distinct, satisfying sound effects for card draw, card hover, card play, and stance-flipping.
2. **State & Threshold Signaling:** Auditory markers for Allure meter threshold crossings and state transitions (e.g. Composure vs. Abandon).
3. **Responsive Combat:** Distinct audio hits for physical strikes, defensive blocks, energy depletion, and status affliction.
4. **Public SFW Presentation:** All soundtrack and SFX assets remain SFW across base game and promotional materials.

---

## 2. Sound Categories

| Category | Typical Assets | Implementation |
| --- | --- | --- |
| Card Interaction | Deck shuffle, card slide, hand draw, stance flip, card play | Short, crisp audio samples; slight pitch randomization (±5%) |
| Combat Effects | Physical impacts, block absorption, energy pulse, debuff tick | Layered audio with distinct low/mid/high frequency profiles |
| Meter Events | Allure threshold crossing, composure break | Resonant musical chimes or tension stings |
| Music | Ambient deckbuilding theme, battle track, elite encounter theme | Seamless looping tracks routed through Godot audio buses |

---

## 3. Technical Implementation in Godot 4.7

- Audio assets are loaded as `.ogg` (music/ambience) and `.wav` (low-latency SFX).
- Centralized audio bus layout: `Master`, `Music`, `SFX`, `UI`.
- Managed through reusable `AudioStreamPlayer` and `AudioStreamPlayer2D` nodes with channel pooling to prevent audio clipping during rapid card actions.
- Full volume and mute controls stored in local player settings.
