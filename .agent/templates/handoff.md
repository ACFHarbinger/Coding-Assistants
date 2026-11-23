# Agent handoff: <agent> — <YYYY-MM-DD HH:MM Lisbon>

Guideline: write one of these when the owner asks, or when you notice signs of context rot
(repeating mistakes, forgetting or contradicting owner rulings, losing track of paths or state,
or a very long session). A fresh agent reads it first and confirms with the owner before acting on it.
Save as `.agent/handoffs/<agent>-<YYYY-MM-DD>.md` (add `-2`, `-3` for later sessions that day).

## Goal
What this workstream is for, in one or two sentences.

## Done
- What finished, with commit hashes and branch, and whether main was fast-forwarded. Never pushed.

## Uncommitted / in flight
- Files changed but not committed, with full paths and which worktree.
- Work running elsewhere (other agents, dashboard tasks with ids) and what it is waiting on.

## Owner rulings (latest wins)
- Quote the owner's own words where possible, with date. Note anything that supersedes the docs.

## Open decisions
- Each open question, the options on the table, and who decides. Do not decide these yourself.

## Do not touch
- Protected files and other agents' dirty files.

## Next step
The single exact next action, and whether it already has the owner's go.
