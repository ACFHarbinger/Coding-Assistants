# Troubleshooting

Common issues and their solutions when developing or running Agent Assistants.

---

## Build Issues

### The dashboard does not configure

**Symptom**: `cmake --preset debug` stops at `find_package(Qt6 ...)`.

**Solutions**:

1. Install Qt 6 and the build tools: `sudo apt install cmake ninja-build qt6-base-dev`.
2. `cmake --preset core-only` builds and tests the Qt-free core without Qt.

### Control does not start

**Symptom**: the dashboard's Server screen shows no running server, or
`python3 -m src.main serve` exits at once.

**Solutions**:

1. Run it by hand from `control/` with `PYTHONPATH=.` to see the error.
2. Port 8878 may be taken; pass `--port`. Port 8877 is Rogue Play's.
3. A non-loopback `--host` is refused until an account exists
   (`python3 -m src.main accounts bootstrap <name>`).

### Memory, keyring or sync calls fail with a worker error

Those run in worker processes under the repo `.venv`. Run `uv sync`, or set
`CA_WORKER_PYTHON` to a Python that has the `migration` dependency group.

---

## LLM Provider Issues

### "No models found" for Ollama

**Symptom**: Ollama provider shows no available models.

**Solutions**:

1. Verify Ollama is running:
   ```bash
   ollama list
   ```

2. If no models appear, pull one:
   ```bash
   ollama pull llama3.2
   ```

3. Ensure `ollama` is on your `$PATH`:
   ```bash
   which ollama
   ```

### OpenCode provider not working

**Symptom**: OpenCode Zen provider fails or shows no models.

**Solutions**:

1. Verify `opencode` CLI is installed and on `$PATH`:
   ```bash
   opencode --version
   opencode models
   ```

2. Check that `opencode run` works from the terminal:
   ```bash
   echo "test" | opencode run <model-name>
   ```

### DeepSeek harness does not open

**Symptom**: Launching DeepSeek does not embed a page, or a task never starts.

DeepSeek is the official `dsh` web app, not an OpenCode model. The grid runs `dsh --profile web --no-open` and embeds the printed `dsh web:` URL. One-shot tasks use `dsh --profile headless`.

**Solutions**:

1. Install the CLI (`npm install -g @deepseek-ai/dsh`) or build the pinned checkout:
   ```bash
   git submodule update --init --depth 1 submodules/deepseek
   cd submodules/deepseek && pnpm install && pnpm run build
   ```
2. Put `dsh` on `$PATH`, or leave the built `apps/cli/lib/bin.js` in the submodule so the app can start it with `node`.
3. Set `DEEPSEEK_API_KEY` in Settings → Credentials. The web process receives that key; it is not passed on the command line.

### API key not recognized

**Symptom**: Cloud providers (OpenAI, Google, Anthropic) return authentication errors.

**Solutions**:

1. Check that `env/.env` exists and contains valid keys:
   ```bash
   cat env/.env
   ```

2. Ensure keys are properly formatted (no trailing whitespace, correct quotes):
   ```
   OPENAI_API_KEY='sk-...'
   GOOGLE_GENAI_API_KEY='...'
   ```

3. Restart the app after modifying `.env` -- the `dotenv` crate loads at startup

### Agent hangs or produces no output

**Symptom**: Task appears to be running but no events appear.

**Solutions**:

1. Check the control server's output (the Server screen, or the terminal running `src.main serve`) for errors
2. Verify the selected model exists and the provider is accessible
3. Try a simpler task to isolate whether it's a model or configuration issue
4. Use the Cancel button and try again

### “Start managed” immediately reports that a worker exited

**Symptom**: Orchestrate shows an error such as “managed worker exited
immediately (exit code N)” after clicking **Start managed** for Codex or
Gemini.

**Solutions**:

1. The app has reaped the failed child process; no restart or manual zombie
   cleanup is needed. Use **Start managed** to retry after correcting the
   underlying CLI problem.
2. Verify the selected harness executable works from the same workspace and
   account as the desktop app:
   ```bash
   codex --version
   agy --version
   ```
3. Confirm that the workspace path is absolute and that the supplied real
   thread/conversation ID belongs to that harness. Do not use a placeholder.
4. If it continues to exit, use **Resume in terminal** from Orchestrate. The
   interactive terminal keeps the CLI output visible so provider login,
   configuration, and argument errors can be diagnosed.

### Managed worker stopped after it had started

**Symptom**: A Live terminals card disappears and Harness interfaces shows the
session as **unavailable** or **stopped**.

**Solutions**:

1. This means the managed process exited and was reaped; it is not a live
   session and should not be treated as one.
2. Review the harness CLI in **Resume in terminal** if the exit was
   unexpected, then use **Start managed** to create a fresh managed worker.
3. Repeated exits generally indicate a provider authentication, workspace,
   or harness-session configuration problem rather than an app freeze.

---

## Remote Control Issues

### Android app cannot connect

**Symptom**: Android app shows "Connection failed" when trying to connect to the desktop app.

**Solutions**:

1. Verify the TCP server is started (green status in Remote Control section)
2. Both devices must be on the **same local network** (same WiFi)
3. Check the displayed IP address matches what you enter in the Android app
4. Verify port 5555 is not blocked by a firewall:
   ```bash
   # Linux: check if port is listening
   ss -tlnp | grep 5555
   ```
5. On Linux, allow the port through the firewall:
   ```bash
   sudo ufw allow 5555/tcp
   ```

### TCP server won't start

**Symptom**: Clicking "Start Server" fails or shows an error.

**Solutions**:

1. Check if port 5555 is already in use:
   ```bash
   ss -tlnp | grep 5555
   ```

2. Kill any existing process on that port:
   ```bash
   kill $(lsof -t -i:5555)
   ```

3. Verify your network interface is up and has an IP address:
   ```bash
   ip addr show
   ```

---

## Workspace Issues

### Agent resources not loading

**Symptom**: Prompt, rule, and workflow dropdowns are empty.

**Solutions**:

1. Verify the workspace directory contains a `.agent/` folder with the expected structure:
   ```
   .agent/
   ├── prompts/
   │   └── *.md
   ├── rules/
   │   └── *.md
   └── workflows/
       └── *.md
   ```

2. Check file permissions -- the app needs read access to these files

3. Select the workspace directory again (the resource scan happens on directory selection)

---

## Performance Issues

### UI feels sluggish during task execution

**Symptom**: The interface becomes unresponsive when agents are running.

**Solutions**:

1. This typically happens when many events accumulate. The event log grows unbounded during long tasks.
2. Large agent responses can cause render bottlenecks. This is a known area for improvement (see [ROADMAP.md](moon/ROADMAP.md)).
3. Avoid running agents with extremely verbose output settings.

### High memory usage

**Symptom**: Application memory grows significantly during use.

**Solutions**:

1. Control keeps the last 1024 events in its ring buffer; screens that keep their own history grow until they are reopened.
2. Large workspaces with many files in `.agent/` may use more memory during resource scanning.
3. Multiple concurrent TCP connections can increase memory usage from broadcast channel buffers.

---

## Getting Help

If your issue isn't covered here:

1. Check the control server's output and `<data root>/control/access.jsonl`
2. Search existing GitHub issues
3. Open a new issue with:
   - Your OS and version
   - Python, Qt and (for the TUI) Rust versions
   - Steps to reproduce
   - Terminal and console error output
