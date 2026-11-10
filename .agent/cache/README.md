# `.agent/cache/` — multi-agent coordination

- [`AGENT_BUS.md`](AGENT_BUS.md): the one shared channel. Append only, re-read before writing, commit only your own paths, no pushes without the owner.
- `archive/`: old bus rounds. Not for routine reading.
