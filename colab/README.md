# colab MCP server

Lets agents use Google Colab runtimes through the official
[`google-colab-cli`](https://github.com/googlecolab/google-colab-cli) (pinned to 0.8.1,
also installed in the root `.venv` as `.venv/bin/colab`).

Unlike the other servers here it is **not offline**: code and files sent through it go to
Google, and accelerator runtimes use the account's compute units. Linux and macOS only.

## Sign in once

Agents cannot sign in. In your own terminal:

```bash
.venv/bin/colab sessions     # prints a link; paste the code it gives you
```

The token is kept in the OS keyring. The CLI asks for these Google scopes: profile, email,
`cloud-platform`, `colaboratory` and `drive.file`. `.venv/bin/colab logout` removes it.
To use gcloud Application Default Credentials instead, set `COLAB_MCP_AUTH=adc` for the server.

## Tools

| Tool | Does |
|---|---|
| `health` | CLI version and the limits below; does not contact the account |
| `list_sessions`, `session_status`, `compute_usage` | what is running and what it costs |
| `new_session`, `stop_session` | rent and release a runtime |
| `run_job` | rent, run one script, release |
| `run_code`, `run_file`, `install_packages` | work inside a runtime |
| `list_files`, `upload_file`, `download_file` | move files |

## Limits built into the server

They are in `src/limits.py`. The `colab` command itself has none of them.

- **Upload and run:** only files in this checkout that git tracks, or that sit in
  `temp/colab/`. Key, anchor, reference-frame, T2 and secret files, and everything
  under `config/`, `git/private/` and `pipeline/src/filter/`, are refused by path.
- **Download:** only into `temp/colab/`, without overwriting unless asked.
- **Spend:** anything but a plain CPU runtime needs `confirm_spend=true`. Unknown
  accelerator names are refused (the CLI would rent an A100).
- **Not offered:** Drive mounting, VM credentials, SSH, REPL, `stop --all`, payment, update.

`run_code` sends whatever text it is given, and none of the tools screens prompts.

## Tests

```bash
uv run --directory mcp/colab pytest
```

They use a stub CLI. No test signs in or rents a runtime.
