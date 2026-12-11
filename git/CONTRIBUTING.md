# Contributing

[![License](https://img.shields.io/badge/License-AGPL--3.0-blue)](../LICENSE)

Guidelines for contributing to Coding Assistants.

---

## Getting Started

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/your-username/Coding-Assistants.git
   cd Coding-Assistants
   ```
3. Set up the development environment (see [DEVELOPMENT.md](../docs/DEVELOPMENT.md))
4. Create a feature branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```

---

## Development Workflow

### Before Writing Code

1. **Check existing issues** -- Someone may already be working on it
2. **Open an issue first** for significant changes to discuss the approach
3. **Read the architecture docs** ([ARCHITECTURE.md](../docs/ARCHITECTURE.md)) to understand the system

### Making Changes

1. Follow the existing code style (see [Code Standards](#code-standards) below)
2. Keep changes focused -- one feature or fix per branch
3. Update documentation if your change affects:
   - IPC commands (update `AGENTS.md` command table)
   - Dependencies (update `DEPENDENCIES.md`)
   - Architecture (update `ARCHITECTURE.md`)
   - Security-relevant behavior (update `SECURITY.md`)

### Testing Your Changes

```bash
just test::control        # control suite (also on Python 3.12)
just test::dashboard      # dashboard build + offscreen ctest
just test::tui            # crates/tui
just lint                 # rustfmt + clippy for crates/tui, source length
just start                # dashboard smoke test
```

See [TESTING.md](../docs/TESTING.md) for the full testing strategy.

---

## Commit Messages

Use clear, descriptive commit messages:

```
<type>: <short description>

<optional longer description>
```

### Types

| Type       | Use For                                     |
| ---------- | ------------------------------------------- |
| `feat`     | New feature                                 |
| `fix`      | Bug fix                                     |
| `refactor` | Code restructuring (no behavior change)     |
| `docs`     | Documentation changes                       |
| `style`    | Formatting, whitespace (no logic change)    |
| `test`     | Adding or updating tests                    |
| `chore`    | Build config, dependencies, tooling         |

### Examples

```
feat: add temperature parameter to LLM provider config

fix: prevent path traversal in resource file reads

docs: update ARCHITECTURE.md with TCP server protocol details

refactor: extract ModelSelect into separate component
```

---

## Pull Request Process

1. **Update your branch** with the latest `main`:
   ```bash
   git fetch origin
   git rebase origin/main
   ```

2. **Push your branch**:
   ```bash
   git push origin feature/your-feature-name
   ```

3. **Open a Pull Request** against `main` with:
   - Clear title describing the change
   - Description of what changed and why
   - Link to related issue(s) if applicable
   - Screenshots for UI changes

4. **Address review feedback** -- Push additional commits to the same branch

5. **Merge** -- Maintainers will merge after approval

### PR Checklist

- [ ] The control suite passes on Python 3.12 and 3.14, and the dashboard builds with ctest green
- [ ] New routes follow the route contract (`control/src/agents/routes/__init__.py`) and their roles are right
- [ ] Dashboard screens and the TUI match the route bodies they call
- [ ] No secrets or API keys are committed
- [ ] Documentation is updated for user-facing changes
- [ ] Security checklist reviewed (see [SECURITY.md](../docs/SECURITY.md))

---

## Code Standards

### Python (`control/`, `mcp/`)

- **Standard library only** under `control/src`, except worker processes in
  `control/src/agents/workers/<name>/`
- `from __future__ import annotations`, type hints, short docstrings
- **Errors**: raise `JobError(message, status)`; read outside JSON with `src/agents/serde_json.py`

### C++ (`dashboard/`)

- Rogue Play's dashboard style and the `rp::dashboard` namespace
- Logic in Qt-free `*_core` files, covered by ctest

### Rust (`crates/tui`)

- **Formatting**: `rustfmt` defaults; **linting**: `cargo clippy -p tui` without warnings

---

## Architecture Guidelines

### Adding New Features

1. **A route**: a family is one module under `control/src/agents/routes/`
   exporting `ROUTES`; bodies use the Rust parameter names in snake_case, and
   agent ids go in the body or query, never the path
2. **A screen**: `dashboard/src/screens/ca_<name>/`, registered with `add_screen`
3. **A new LLM provider**: `control/src/agents/llm/`

### Security Considerations

Before submitting:

- No shell invocations (`sh -c`, `bash -c`, `cmd /c`)
- File paths validated and sandboxed to workspace
- User input not interpolated into command arguments
- Routes that run a process, touch a path or change settings, credentials, roles, oversight or the audit are `OVERSEER`

See the full checklist in [SECURITY.md](../docs/SECURITY.md).

---

## Reporting Issues

### Bug Reports

Include:
- Operating system and version
- Python, Qt and (for the TUI) Rust versions
- Steps to reproduce
- Expected vs actual behavior
- Control server output

### Feature Requests

Include:
- Description of the desired feature
- Use case / motivation
- Proposed approach (if any)

Use the `enhancement` label for feature requests.

---

## License

By contributing, you agree that your contributions will be licensed under the [GNU Affero General Public License v3.0](../LICENSE).
