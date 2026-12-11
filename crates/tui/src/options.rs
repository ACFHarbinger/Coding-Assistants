//! Invocation options and selector flags for `ca tui`.
//!
//! The control address is not an option field (the `ca` CLI builds this struct
//! literally): `run` reads `CA_CONTROL_URL` (default `http://127.0.0.1:8878`)
//! and `CA_CONTROL_TOKEN` from the environment.

use std::path::PathBuf;

/// Invocation options passed to the `ca tui` application runner.
#[derive(Debug, Clone, Default)]
pub struct TuiOptions {
    /// Data directory whose `settings.toml` is watched for edits by another
    /// instance (defaults to the data directory control reports).
    pub home: Option<PathBuf>,
    /// Override the active workspace path for this invocation.
    pub workspace: Option<PathBuf>,
    /// Override the active session ID for this invocation.
    pub session: Option<String>,
    /// Persist the specified invocation workspace as the default workspace setting.
    pub set_as_default_workspace_settings: bool,
    /// Persist the specified invocation session as the default session setting.
    pub set_as_default_session_settings: bool,
}

impl TuiOptions {
    /// Parse the `ca-tui` flags (the ones Python `ca tui` passes on, after the
    /// program name). `Ok(None)` means `--help` was asked for.
    pub fn from_args<I, S>(args: I) -> Result<Option<TuiOptions>, String>
    where
        I: IntoIterator<Item = S>,
        S: Into<String>,
    {
        let mut opts = TuiOptions::default();
        let mut args = args.into_iter().map(Into::into);
        while let Some(arg) = args.next() {
            let (flag, inline) = match arg.split_once('=') {
                Some((flag, value)) if flag.starts_with("--") => {
                    (flag.to_string(), Some(value.to_string()))
                }
                _ => (arg.clone(), None),
            };
            let mut value = |name: &str| -> Result<String, String> {
                inline
                    .clone()
                    .or_else(|| args.next())
                    .ok_or_else(|| format!("{name} needs a value"))
            };
            match flag.as_str() {
                "--home" => opts.home = Some(PathBuf::from(value("--home")?)),
                "--workspace" => opts.workspace = Some(PathBuf::from(value("--workspace")?)),
                "--session" => opts.session = Some(value("--session")?),
                "--set-as-default-workspace-settings" if inline.is_none() => {
                    opts.set_as_default_workspace_settings = true
                }
                "--set-as-default-session-settings" if inline.is_none() => {
                    opts.set_as_default_session_settings = true
                }
                "-h" | "--help" => return Ok(None),
                _ => return Err(format!("unexpected argument '{arg}'")),
            }
        }
        Ok(Some(opts))
    }
}

/// Usage text of the `ca-tui` binary.
pub const USAGE: &str = "\
Usage: ca-tui [--home DIR] [--workspace DIR] [--session ID]
              [--set-as-default-workspace-settings] [--set-as-default-session-settings]

Talks to CA control at CA_CONTROL_URL (default http://127.0.0.1:8878),
with CA_CONTROL_TOKEN as the bearer token when set.
";
