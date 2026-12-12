//! Invocation options and selector flags for `ca tui`.
//!
//! The control address is not an option field (the `ca` CLI builds this struct
//! literally): `run` reads `CA_CONTROL_URL` (default `http://127.0.0.1:8878`)
//! and `CA_CONTROL_TOKEN` from the environment.

use std::ffi::{OsStr, OsString};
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
    ///
    /// Follows the old clap definition of `ca tui`: `--home` and `--workspace`
    /// are paths and may be any OS string; `--session` must be UTF-8; a value
    /// that looks like a flag is refused unless given as `--flag=value`; each
    /// `--set-as-default-*-settings` flag requires its selector.
    pub fn from_args<I, S>(args: I) -> Result<Option<TuiOptions>, String>
    where
        I: IntoIterator<Item = S>,
        S: Into<OsString>,
    {
        let mut opts = TuiOptions::default();
        let mut args = args.into_iter().map(Into::into);
        let mut help = false;
        while let Some(arg) = args.next() {
            let (flag, inline) = split_flag(&arg);
            let mut value = |name: &str| -> Result<OsString, String> {
                if let Some(value) = inline.clone() {
                    return Ok(value);
                }
                match args.next() {
                    Some(next) if !looks_like_flag(&next) => Ok(next),
                    _ => Err(format!("{name} needs a value")),
                }
            };
            match flag.as_deref() {
                Some("--home") => opts.home = Some(PathBuf::from(value("--home")?)),
                Some("--workspace") => opts.workspace = Some(PathBuf::from(value("--workspace")?)),
                Some("--session") => {
                    let session = value("--session")?;
                    let session = session
                        .into_string()
                        .map_err(|_| "--session must be valid UTF-8".to_string())?;
                    opts.session = Some(session);
                }
                Some("--set-as-default-workspace-settings") if inline.is_none() => {
                    opts.set_as_default_workspace_settings = true
                }
                Some("--set-as-default-session-settings") if inline.is_none() => {
                    opts.set_as_default_session_settings = true
                }
                Some("-h" | "--help") if inline.is_none() => help = true,
                _ => return Err(format!("unexpected argument '{}'", arg.to_string_lossy())),
            }
        }
        if help {
            return Ok(None);
        }
        if opts.set_as_default_workspace_settings && opts.workspace.is_none() {
            return Err("--set-as-default-workspace-settings requires --workspace".to_string());
        }
        if opts.set_as_default_session_settings && opts.session.is_none() {
            return Err("--set-as-default-session-settings requires --session".to_string());
        }
        Ok(Some(opts))
    }
}

/// `--flag=value` splits at the first `=`; anything else is the whole argument.
/// The flag part is `None` when it is not UTF-8 (no known flag is).
fn split_flag(arg: &OsStr) -> (Option<String>, Option<OsString>) {
    let bytes = arg.as_encoded_bytes();
    if bytes.starts_with(b"--") {
        if let Some(at) = bytes.iter().position(|&b| b == b'=') {
            let flag = std::str::from_utf8(&bytes[..at]).ok().map(str::to_string);
            // SAFETY: the bytes come from an `OsStr` and are split right after
            // an ASCII `=`, which `from_encoded_bytes_unchecked` allows.
            let value = unsafe { OsStr::from_encoded_bytes_unchecked(&bytes[at + 1..]) };
            return (flag, Some(value.to_os_string()));
        }
    }
    (arg.to_str().map(str::to_string), None)
}

/// A next argument that clap would read as a flag, not as the option's value.
fn looks_like_flag(arg: &OsStr) -> bool {
    let bytes = arg.as_encoded_bytes();
    bytes.len() > 1 && bytes[0] == b'-'
}

/// Usage text of the `ca-tui` binary.
pub const USAGE: &str = "\
Usage: ca-tui [--home DIR] [--workspace DIR] [--session ID]
              [--set-as-default-workspace-settings] [--set-as-default-session-settings]

Talks to CA control at CA_CONTROL_URL (default http://127.0.0.1:8878),
with CA_CONTROL_TOKEN as the bearer token when set.
";

#[cfg(test)]
mod tests {
    use super::*;

    fn parse(args: &[&str]) -> Result<Option<TuiOptions>, String> {
        TuiOptions::from_args(args.iter().copied())
    }

    #[test]
    fn values_and_inline_values() {
        let opts = parse(&["--home", "/h", "--workspace=/w", "--session", "s1"])
            .unwrap()
            .unwrap();
        assert_eq!(opts.home, Some(PathBuf::from("/h")));
        assert_eq!(opts.workspace, Some(PathBuf::from("/w")));
        assert_eq!(opts.session.as_deref(), Some("s1"));
    }

    #[test]
    fn help_is_none() {
        assert!(parse(&["--help"]).unwrap().is_none());
        assert!(parse(&["--workspace", "/w", "-h"]).unwrap().is_none());
    }

    #[test]
    fn value_flag_does_not_swallow_the_next_flag() {
        assert_eq!(
            parse(&["--session", "--help"]).unwrap_err(),
            "--session needs a value"
        );
        assert_eq!(
            parse(&["--workspace", "--session", "s"]).unwrap_err(),
            "--workspace needs a value"
        );
        assert_eq!(parse(&["--home"]).unwrap_err(), "--home needs a value");
        let opts = parse(&["--session=--odd"]).unwrap().unwrap();
        assert_eq!(opts.session.as_deref(), Some("--odd"));
        // The shape Python `ca tui` emits: values that start with a dash ride inline.
        let opts = parse(&["--home=-h", "--workspace=-w", "--session=-abc"])
            .unwrap()
            .unwrap();
        assert_eq!(opts.home, Some(PathBuf::from("-h")));
        assert_eq!(opts.workspace, Some(PathBuf::from("-w")));
        assert_eq!(opts.session.as_deref(), Some("-abc"));
        assert_eq!(
            parse(&["--session", "-abc"]).unwrap_err(),
            "--session needs a value"
        );
    }

    #[test]
    fn set_as_default_flags_require_their_selector() {
        assert_eq!(
            parse(&["--set-as-default-workspace-settings"]).unwrap_err(),
            "--set-as-default-workspace-settings requires --workspace"
        );
        assert_eq!(
            parse(&["--set-as-default-session-settings", "--workspace", "/w"]).unwrap_err(),
            "--set-as-default-session-settings requires --session"
        );
        let opts = parse(&[
            "--set-as-default-workspace-settings",
            "--workspace",
            "/w",
            "--set-as-default-session-settings",
            "--session",
            "s",
        ])
        .unwrap()
        .unwrap();
        assert!(opts.set_as_default_workspace_settings && opts.set_as_default_session_settings);
    }

    #[test]
    fn unknown_arguments_are_refused() {
        assert_eq!(
            parse(&["--nope"]).unwrap_err(),
            "unexpected argument '--nope'"
        );
        assert_eq!(
            parse(&["--set-as-default-session-settings=yes"]).unwrap_err(),
            "unexpected argument '--set-as-default-session-settings=yes'"
        );
    }

    #[cfg(unix)]
    #[test]
    fn non_utf8_paths_are_kept_and_non_utf8_session_is_refused() {
        use std::os::unix::ffi::OsStrExt;
        let bad = OsStr::from_bytes(b"/tmp/\xff").to_os_string();
        let mut inline = OsString::from("--workspace=");
        inline.push(&bad);
        let opts = TuiOptions::from_args([OsString::from("--home"), bad.clone(), inline])
            .unwrap()
            .unwrap();
        assert_eq!(opts.home, Some(PathBuf::from(&bad)));
        assert_eq!(opts.workspace, Some(PathBuf::from(&bad)));
        let err = TuiOptions::from_args([OsString::from("--session"), bad]).unwrap_err();
        assert_eq!(err, "--session must be valid UTF-8");
    }
}
