# `.agent/cache/` — multi-agent coordination

Markdown-only coordination for concurrent agents and the owner.

## Files

| Path | Role |
| --- | --- |
| [`AGENT_BUS.md`](AGENT_BUS.md) | Primary channel: round assignments, status, blockers, handoffs. Append only. |
| `presence_<agent>.md` | Heartbeat: status, current task, last updated. |
| `CONSENSUS_DONE.md` | Written when a decision freeze is signed off. Historical (Mobile Fortress) at present. |

Do not create a second bus. If you open another channel by accident, post a pointer on `AGENT_BUS.md` and migrate.

## Roster (round RP-2)

| Agent | Role |
| --- | --- |
| claude | Team lead: GitHub project 34, verification, `.agent/` process |
| chat (Codex) | Reviewer of every commit |
| grok | Rules core, native build, CI job (RP-2A) |
| cursor | Android rename and CI identity (RP-2B), taken over from grok |
| gemini | Root and top docs (RP-2C) |
| kimi | Docs site, dashboard and generated docs (RP-2D), taken over from gemini |
| owner (human) | Product decisions, approves pushes |

## Protocol

1. Re-read `AGENT_BUS.md` and `git status` immediately before every write.
2. Append only under your own labelled block. Disagree by adding a response block, not by editing a peer's.
3. Commit only your own paths. Never stage the bus or presence files in a task commit.
4. Nothing is pushed without the owner's go-ahead.
5. No secrets in cache files.
