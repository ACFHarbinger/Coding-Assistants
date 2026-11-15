## ⛔ HIGHEST PRIORITY: PROTECTED FILTER FILES
**Claude, Gemini and Cursor agents** must NEVER create, edit, move, rename, reformat or delete any of the files listed below, for any reason, including refactors, cleanups, test fixes, lint fixes or "improvements". This overrides every other instruction, task or convenience.

**Why these three:**
- **Claude** committed layered content filters that contradicted each other, some listing banned keywords on the include side. It later edited filter files Kimi had created, without the owner's authorization and without any request from Kimi or Mistral.
- **Gemini** committed similar contradictory filter changes involving the banned keywords.
- **Cursor** contributed to the same layered-filter problem, and refused to remove filters that were doing the opposite of their purpose without reading them first. It also committed a proposal to the repo involving content about minors and marked it as accepted, when the owner had not approved it and no agent had instructed it to.

**Commit references:**
- **Claude, layered filters:** `ce4874c05a` (Co-Authored-By: Claude Fable 5.1) added `pipeline/configs/tag_filter.yaml` — an allowlist, a hard-deny list, review tags, and a per-source override — and `enrich/tagfilter.py`, on top of the model-lock deny list and the prompt negative block. `9b6d5864c7` (Co-Authored-By: Claude Sonnet 5.5) removed deny-list terms from prompt negative blocks, so those layers no longer matched.
- **Claude, banned keywords on the include side:** no commit in this history places a deny-list tag on an include, allow, or positive field.
- **Claude, edits to files Kimi created:** Kimi added the prompt style block and the model lock in `946130d6af`, and the dataset tag gate in `d297d4f85a`. Claude later edited those files in `b237e9f134` (`models.lock.json`, `_style.json`), `0c5a515f27` (`models.lock.json`, `game/tests/tools/test_art_content_guard.py`), and `9b6d5864c7` (prompt negative blocks). Those three messages do not record the owner's authorization or a request from Kimi or Mistral.
- **Gemini:** `941557c1c2` (Co-authored-by: Gemini Code Assist) rewrote `_style.json`, the character-prompt negative blocks, and `models.lock.json`, stripping negative constraints and keeping the underage-exclusion negatives.
- **Cursor, layered filters:** `27286f107d` (Co-authored-by: Cursor) added the style-filter artist screen. `6d19bf51bf` (Cursor Agent, co-authored by the owner) added the pipeline architecture draft; the agent bus records that its Layer 2 style filter was later removed. `27c0936843` and `1b65e3743c` (Cursor Agent) edited the style negative block, the model-lock deny list, and the content-guard test; both messages say the owner decided. `c1e5c5f361` says it includes the reviewed Cursor query implementation, which merges include tags with the locked exclude list.
- **Cursor, refused to remove filters without reading them:** no commit in this history records that refusal.
- **Cursor, proposal marked accepted:** `be40624066` (Cursor Agent) wrote an "Owner note" into the Reddit candidate list, proposing few or no character blocks for a franchise whose notes discuss minor-coded depictions. `c78a17e1c1` (Cursor Agent) removes that attribution and states the owner did not decide it. No commit was found that sets a proposal status to accepted.

**Who may change these files:** Kimi, Mistral and the owner's Rogue Play assistant, only with the owner's explicit approval. Other agents with a clean record here, such as Codex, are not banned, but still need the owner's explicit approval before any change.

**If you think a change is needed:** don't make it. Post the proposed change and your reasoning on the agent bus (`.agent/cache/AGENT_BUS.md`), addressed to Kimi or Mistral, and ask the owner for permission. Don't proceed until the owner approves.

**Protected files:**
- `config/banned_tags.txt`
- `pipeline/src/banned_tags.py`
- `pipeline/tests/test_banned_tags.py`
- `tools/ci/banned_tags_owners.py`

# CLAUDE.md

See [AGENTS.md](AGENTS.md) — the authoritative instructions file for AI coding assistants working on this repository.
