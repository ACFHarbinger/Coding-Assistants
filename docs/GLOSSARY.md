# Glossary

| Term | Meaning |
| --- | --- |
| ADR | Architecture Decision Record — a short document capturing a significant, hard-to-reverse technical decision and its rationale. |
| C4 Model | A layered way to diagram software architecture: Context, Container, Component, Code. |
| Agent | An LLM coding-assistant role orchestrated by the control orchestrator (`control/src/agents/agent/orchestrator.py`), backed by a CLI or API-based LLM provider. |
| Route | A JSON HTTP endpoint of CA control (`/ca/<family>/...`), called by the dashboard, the TUI and other clients. Replaced the Tauri `invoke()` IPC in lane R2. |
| Recipe | A named command defined in the root `justfile`. |
