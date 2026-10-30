# Participant Consent & Data Privacy Disclosure

> **Milestone**: Month-One Gate G4 (Week 4: 2–8 Nov 2026)<br>
> **Source Roadmap Sections**: [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md) §3 (Adult content as a mechanic), §6 (Playtest protocol)<br>
> **Technical References**: [`docs/telemetry.md`](../telemetry.md), [`game/tools/playtest/playtest_bundle.py`](../../game/tools/playtest/playtest_bundle.py)<br>
> **Status**: Active Disclosure & Policy Notice

---

## 1. Voluntary Participation & Age Verification

Participation in the **Project Rogue Play** playtest is completely voluntary:

1. **Age Requirement**: You must be at least **18 years of age** to participate. By launching the build or agreeing to play, you confirm that you are of legal adult age.
2. **Right to Withdraw**: You may pause, stop playing, or withdraw from the session at any time for any reason without penalty or pressure.
3. **Adult Theme Disclosure**: The build contains suggestive character art, romantic themes, and adult-oriented dialogue (T1 Presentation Tier per Roadmap §3). Characters and themes are designed exclusively for mature audiences.

---

## 2. Data Privacy Principles

We believe in strict, uncompromising data privacy:

- **Local Storage Only**: The game client contains **zero network telemetry beacons, background analytics SDKs, or cloud synchronization routines**. The build does not transmit any data over the internet.
- **Opt-In Telemetry (Default OFF)**: Combat telemetry is controlled by an explicit toggle in **Settings → Gameplay**. It is **disabled by default**. If disabled, no telemetry files are generated on your machine.
- **Zero Personally Identifiable Information (PII)**: The game never records usernames, account credentials, IP addresses, MAC addresses, hardware serial numbers, device fingerprints, or file paths outside the dedicated application directory.

---

## 3. What Is Recorded Locally (When Opted In)

If you explicitly enable telemetry in **Settings → Gameplay**, the game writes local files to your machine under the standard Godot user directory (`user://`):

| File | Location | Contents & Purpose |
| --- | --- | --- |
| `<run_id>.jsonl` | `user://telemetry/` | Combat state progression: random seed, starting deck ID, card play sequences, energy usage, Allure meter changes, stance shifts, and fight outcomes (`win`/`loss`). The only timestamp recorded is the initial session start time (`started_at`). |
| `godot.log` | `user://logs/` | Standard Godot engine console output, used for identifying technical bugs or script errors. |
| `settings.cfg` | `user://` | User display, audio, and gameplay preferences. |

---

## 4. Playtest Evidence Bundle (`playtest-bundle.zip`)

At the conclusion of a playtest session, testers may optionally provide an evidence bundle to help developers diagnose balance and stability issues.

### Generating the Bundle
The bundle is compiled using the command:
```bash
just playtest-bundle
```
*(Or by manually archiving the files from the Godot application data directory).*

### Sanitization & Stripping Guarantees
Before `playtest-bundle.zip` is created, the packaging script (`game/tools/playtest/playtest_bundle.py`) applies automated privacy filters:
1. **Identifier Stripping**: Any settings key containing `hostname`, `username`, `user_name`, `machine`, `device`, `email`, `guid`, `uuid`, or named `host`, `user`, or `name` is automatically removed.
2. **Path Sanitization**: Absolute paths containing your home directory or referencing locations outside `user://` are stripped or rewritten to relative `user://` references.
3. **System Anonymization**: The bundled `build_info.json` includes only the generic OS name (e.g. `Linux`, `x86_64`), engine version (`Godot 4.7.2`), and git commit hash. Your computer hostname is never included.
4. **Transparent Inspection**: The resulting `playtest-bundle.zip` is stored locally in your project root. You are invited to open and inspect the contents of the archive before sending it to the team.

---

## 5. Facilitator & Tester Agreement

```text
[ ] I confirm that I am at least 18 years of age.
[ ] I understand that participation is voluntary and that I may withdraw at any time.
[ ] I have been informed that the prototype contains suggestive and romantic adult themes.
[ ] I understand that game data is stored locally and that submitting a playtest bundle is optional.

Participant Slot ID: ______________________
Date:                 ______________________
```
