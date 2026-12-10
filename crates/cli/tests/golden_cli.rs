//! Golden recorder, lane P1 unit `cli` (docs/planning/dashboard-migration.md §7).
//! Writes only fixtures/golden/cli/.
//!
//! Every test runs the real `ca` binary in a sandbox: `CA_HOME` and `HOME` are fresh
//! tempdirs (labelled `<ca_home>` and `<home>`), the environment is cleared, secrets use
//! the file backend inside `CA_HOME` (never the OS keyring), and the embedder points at a
//! closed loopback port so the offline path is taken without touching the network.
//! Each `fixtures/golden/cli/<subcommand>.json` is `{"cases": [{argv, exit_code, stdout,
//! stderr}]}`. stdout/stderr are kept as text (the port must print the same bytes) and
//! normalized in place: embedded RFC 3339 timestamps become `<ts:N>`, UUIDs `<uuid:N>`,
//! 64-hex digests `<hex64:N>`, and a few documented volatile values are masked.
//!
//! Record with `CA_GOLDEN_RECORD=1 cargo test -p cli --test golden_cli`.

use hub::golden::{check_or_record, Normalizer};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::Duration;
use tempfile::TempDir;

const AREA: &str = "cli";
const BIN: &str = env!("CARGO_BIN_EXE_ca");
/// A UUID no command ever creates, for "unknown id" cases.
const MISSING: &str = "00000000-0000-4000-8000-000000000000";

// ---------------------------------------------------------------------------
// Sandbox and recorder
// ---------------------------------------------------------------------------

struct Sandbox {
    ca_home: TempDir,
    home: TempDir,
}

impl Sandbox {
    fn new() -> Self {
        Self {
            ca_home: tempfile::tempdir().expect("ca_home tempdir"),
            home: tempfile::tempdir().expect("home tempdir"),
        }
    }

    fn ca_home(&self) -> &Path {
        self.ca_home.path()
    }

    fn home(&self) -> &Path {
        self.home.path()
    }

    /// An absolute workspace directory inside the sandbox HOME.
    fn workspace(&self, name: &str) -> PathBuf {
        let dir = self.home().join(name);
        std::fs::create_dir_all(&dir).expect("create workspace");
        dir
    }

    fn command(&self, argv: &[String]) -> Command {
        let mut cmd = Command::new(BIN);
        cmd.args(argv)
            .env_clear()
            .env("PATH", "/usr/bin:/bin")
            .env("HOME", self.home())
            .env("CA_HOME", self.ca_home())
            .env("CA_SECRET_BACKEND", "file")
            .env("HF_HUB_OFFLINE", "1")
            // fastembed ignores HF_HUB_OFFLINE; a closed loopback port makes any model
            // fetch fail at once, so the offline (no-embedder) path is exercised.
            .env("HF_ENDPOINT", "http://127.0.0.1:1")
            .env("TZ", "UTC")
            .env("LANG", "C")
            .current_dir(self.home());
        cmd
    }
}

struct Out {
    code: Option<i32>,
    stdout: String,
    stderr: String,
}

impl Out {
    fn json(&self) -> Value {
        serde_json::from_str(&self.stdout)
            .unwrap_or_else(|e| panic!("stdout is not JSON ({e}): {}", self.stdout))
    }

    fn id(&self) -> String {
        self.json()["id"]
            .as_str()
            .unwrap_or_else(|| panic!("no id in {}", self.stdout))
            .to_string()
    }
}

struct Rec<'a> {
    sb: &'a Sandbox,
    norm: Normalizer,
    hex: HashMap<String, String>,
    /// Exact strings replaced after the normalizer pass (e.g. short id prefixes).
    literals: Vec<(String, String)>,
    /// Digests of fixed synthetic content: deterministic, so kept verbatim.
    keep_hex: Vec<String>,
    cases: Vec<Value>,
}

impl<'a> Rec<'a> {
    fn new(sb: &'a Sandbox) -> Self {
        let mut norm = Normalizer::new();
        norm.add_path(sb.ca_home().to_string_lossy().into_owned(), "<ca_home>");
        norm.add_path(sb.home().to_string_lossy().into_owned(), "<home>");
        Self {
            sb,
            norm,
            hex: HashMap::new(),
            literals: Vec::new(),
            keep_hex: Vec::new(),
            cases: Vec::new(),
        }
    }

    fn exec(&self, argv: &[String], stdin: Option<&str>) -> Out {
        let mut cmd = self.sb.command(argv);
        cmd.stdout(Stdio::piped()).stderr(Stdio::piped());
        cmd.stdin(if stdin.is_some() {
            Stdio::piped()
        } else {
            Stdio::null()
        });
        let mut child = cmd.spawn().expect("spawn ca");
        if let Some(input) = stdin {
            child
                .stdin
                .take()
                .unwrap()
                .write_all(input.as_bytes())
                .expect("write stdin");
        }
        let output = child.wait_with_output().expect("wait ca");
        Out {
            code: output.status.code(),
            stdout: String::from_utf8_lossy(&output.stdout).into_owned(),
            stderr: String::from_utf8_lossy(&output.stderr).into_owned(),
        }
    }

    fn push(&mut self, argv: &[String], stdin: Option<&str>, out: &Out, extra: Option<Value>) {
        let argv: Vec<Value> = argv.iter().map(|a| Value::String(self.text(a))).collect();
        let mut case = json!({
            "argv": argv,
            "exit_code": out.code,
            "stdout": self.text(&out.stdout),
            "stderr": self.text(&out.stderr),
        });
        if let Some(input) = stdin {
            case["stdin"] = Value::String(self.text(input));
        }
        if let Some(extra) = extra {
            for (k, v) in extra.as_object().unwrap() {
                case[k] = self.norm.normalize(v.clone());
            }
        }
        self.cases.push(case);
    }

    /// Run `ca <argv>` and record the case.
    fn run<S: AsRef<str>>(&mut self, argv: &[S]) -> Out {
        let argv: Vec<String> = argv.iter().map(|s| s.as_ref().to_string()).collect();
        let out = self.exec(&argv, None);
        self.push(&argv, None, &out, None);
        out
    }

    fn run_stdin<S: AsRef<str>>(&mut self, argv: &[S], stdin: &str) -> Out {
        let argv: Vec<String> = argv.iter().map(|s| s.as_ref().to_string()).collect();
        let out = self.exec(&argv, Some(stdin));
        self.push(&argv, Some(stdin), &out, None);
        out
    }

    /// Run without recording (setup steps whose output another file already covers).
    fn quiet<S: AsRef<str>>(&self, argv: &[S]) -> Out {
        let argv: Vec<String> = argv.iter().map(|s| s.as_ref().to_string()).collect();
        let out = self.exec(&argv, None);
        assert_eq!(
            out.code,
            Some(0),
            "setup step failed: {argv:?}: {}",
            out.stderr
        );
        out
    }

    /// Record `<path> --help` and recurse into every listed subcommand.
    fn help_tree(&mut self, path: &[&str]) {
        let mut argv: Vec<String> = path.iter().map(|s| s.to_string()).collect();
        argv.push("--help".into());
        let out = self.run(&argv);
        assert_eq!(out.code, Some(0), "help failed for {path:?}");
        for sub in subcommands_in_help(&out.stdout) {
            let mut next: Vec<&str> = path.to_vec();
            next.push(&sub);
            self.help_tree(&next);
        }
    }

    /// Normalize one output text: timestamps, 64-hex digests and masked volatile
    /// values first, then the shared paths/UUIDs pass of [`Normalizer`].
    fn text(&mut self, s: &str) -> String {
        let s = replace_timestamps(s, &mut self.norm);
        let s = replace_hex64(&s, &mut self.hex, &self.keep_hex);
        let s = mask_volatile(&s);
        let mut s = self.norm.normalize_str(&s);
        for (from, to) in &self.literals {
            s = s.replace(from.as_str(), to);
        }
        s
    }

    /// Label the first `n` characters of a UUID as `<uuid:K>[..n]`, so a short id
    /// prefix (as the UI shows and `[Memory #prefix]` accepts) normalizes stably.
    fn alias_prefix(&mut self, full: &str, n: usize) -> String {
        let label = self.norm.normalize_str(full);
        let prefix = full[..n].to_string();
        self.literals
            .push((prefix.clone(), format!("{label}[..{n}]")));
        prefix
    }

    /// Record whether a file exists (and its normalized text) as a snapshot entry.
    fn note_exists(&mut self, path: &Path) {
        let label = self.text(&path.to_string_lossy());
        let content = std::fs::read_to_string(path).ok().map(|t| self.text(&t));
        self.cases.push(json!({
            "file": label,
            "exists": content.is_some(),
            "content": content,
        }));
    }

    fn finish(self, name: &str) {
        let value = json!({ "cases": self.cases });
        check_or_record(AREA, &format!("{name}.json"), &value);
    }
}

/// Names under the "Commands:" heading of clap help, minus `help`.
fn subcommands_in_help(help: &str) -> Vec<String> {
    let mut names = Vec::new();
    let mut inside = false;
    for line in help.lines() {
        if line == "Commands:" {
            inside = true;
            continue;
        }
        if inside {
            if !line.starts_with("  ") {
                break;
            }
            let name = line.split_whitespace().next().unwrap_or("");
            if !name.is_empty() && name != "help" {
                names.push(name.trim_end_matches(',').to_string());
            }
        }
    }
    names
}

// ---------------------------------------------------------------------------
// Text normalization helpers
// ---------------------------------------------------------------------------

fn digits(b: &[u8], from: usize, n: usize) -> bool {
    b.len() >= from + n && b[from..from + n].iter().all(u8::is_ascii_digit)
}

/// An RFC 3339 timestamp starting at `i`, if any: `(length, rfc3339 text)`. Also
/// accepts the filename-safe form with `-` for `:` and `.`
/// (`2026-12-10T22-14-45-703950056+00-00`, used for handoff files), returned as
/// regular RFC 3339 so both spellings of one instant share a label.
fn timestamp_at(b: &[u8], i: usize) -> Option<(usize, String)> {
    let date = digits(b, i, 4)
        && b.get(i + 4) == Some(&b'-')
        && digits(b, i + 5, 2)
        && b.get(i + 7) == Some(&b'-')
        && digits(b, i + 8, 2)
        && matches!(b.get(i + 10), Some(b'T') | Some(b't'));
    if !date {
        return None;
    }
    let sep = *b.get(i + 13)?;
    if !(sep == b':' || sep == b'-') {
        return None;
    }
    let time = digits(b, i + 11, 2)
        && digits(b, i + 14, 2)
        && b.get(i + 16) == Some(&sep)
        && digits(b, i + 17, 2);
    if !time {
        return None;
    }
    let text = |from: usize, to: usize| String::from_utf8_lossy(&b[from..to]).into_owned();
    let mut out = format!(
        "{}T{}:{}:{}",
        text(i, i + 10),
        text(i + 11, i + 13),
        text(i + 14, i + 16),
        text(i + 17, i + 19)
    );
    let mut j = i + 19;
    let frac_sep = if sep == b':' { b'.' } else { b'-' };
    if b.get(j) == Some(&frac_sep) && b.get(j + 1).is_some_and(u8::is_ascii_digit) {
        let from = j + 1;
        j += 1;
        while b.get(j).is_some_and(u8::is_ascii_digit) {
            j += 1;
        }
        out.push('.');
        out.push_str(&text(from, j));
    }
    match b.get(j) {
        Some(b'Z') | Some(b'z') => {
            out.push('Z');
            Some((j + 1 - i, out))
        }
        Some(&sign @ (b'+' | b'-'))
            if digits(b, j + 1, 2) && b.get(j + 3) == Some(&sep) && digits(b, j + 4, 2) =>
        {
            out.push(sign as char);
            out.push_str(&format!("{}:{}", text(j + 1, j + 3), text(j + 4, j + 6)));
            Some((j + 6 - i, out))
        }
        _ => None,
    }
}

/// When this test process started; wall-clock stamps written during the run are near it.
fn run_started() -> chrono::DateTime<chrono::Utc> {
    static START: std::sync::OnceLock<chrono::DateTime<chrono::Utc>> = std::sync::OnceLock::new();
    *START.get_or_init(chrono::Utc::now)
}

/// Label for one timestamp. Wall-clock stamps with less than microsecond precision
/// (second-precision schedule `updated_at`, ...) collide or not depending on timing,
/// so numbering them would not be reproducible: they all become `<now>`. Every other
/// stamp (inputs such as `--fire-at`, values derived from them, nanosecond wall-clock
/// stamps) gets the normalizer's numbered `<ts:N>`.
fn timestamp_label(rfc3339: &str, norm: &mut Normalizer) -> String {
    if let Ok(t) = chrono::DateTime::parse_from_rfc3339(rfc3339) {
        let t = t.with_timezone(&chrono::Utc);
        let start = run_started();
        let near_now = t >= start - chrono::Duration::minutes(2)
            && t <= chrono::Utc::now() + chrono::Duration::minutes(2);
        let frac_digits = rfc3339
            .split_once('.')
            .map(|(_, rest)| rest.bytes().take_while(u8::is_ascii_digit).count())
            .unwrap_or(0);
        if near_now && frac_digits < 6 {
            return "<now>".to_string();
        }
    }
    norm.normalize_str(rfc3339)
}

/// Replace every embedded timestamp with its label (see [`timestamp_label`]).
fn replace_timestamps(s: &str, norm: &mut Normalizer) -> String {
    let b = s.as_bytes();
    let mut out = String::with_capacity(s.len());
    let mut i = 0;
    while i < b.len() {
        if let Some((len, rfc3339)) = timestamp_at(b, i) {
            out.push_str(&timestamp_label(&rfc3339, norm));
            i += len;
        } else {
            let ch = s[i..].chars().next().unwrap();
            out.push(ch);
            i += ch.len_utf8();
        }
    }
    out
}

/// Replace standalone runs of exactly 64 hex digits (SHA-256 digests over random ids,
/// clocks or nonces) with `<hex64:N>`, numbered in first-seen order.
fn replace_hex64(s: &str, seen: &mut HashMap<String, String>, keep: &[String]) -> String {
    let b = s.as_bytes();
    let mut out = String::with_capacity(s.len());
    let mut i = 0;
    while i < b.len() {
        if b[i].is_ascii_hexdigit() && (i == 0 || !b[i - 1].is_ascii_alphanumeric()) {
            let mut j = i;
            while j < b.len() && b[j].is_ascii_hexdigit() {
                j += 1;
            }
            let kept = keep.iter().any(|k| k.eq_ignore_ascii_case(&s[i..j]));
            if j - i == 64 && !kept && (j == b.len() || !b[j].is_ascii_alphanumeric()) {
                let key = s[i..j].to_ascii_lowercase();
                let next = seen.len() + 1;
                let label = seen
                    .entry(key)
                    .or_insert_with(|| format!("<hex64:{next}>"))
                    .clone();
                out.push_str(&label);
            } else {
                out.push_str(&s[i..j]);
            }
            i = j;
        } else {
            let ch = s[i..].chars().next().unwrap();
            out.push(ch);
            i += ch.len_utf8();
        }
    }
    out
}

fn sha256_hex(bytes: &[u8]) -> String {
    use sha2::Digest;
    sha2::Sha256::digest(bytes)
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect()
}

/// Replace the JSON number right after `needle` (e.g. `"key": `) with 0.
fn zero_json_number(s: &str, needle: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut rest = s;
    while let Some(pos) = rest.find(needle) {
        let (head, tail) = rest.split_at(pos + needle.len());
        out.push_str(head);
        let end = tail
            .find(|c: char| !(c.is_ascii_digit() || c == '.' || c == '-' || c == 'e'))
            .unwrap_or(tail.len());
        if end > 0 {
            out.push('0');
            rest = &tail[end..];
        } else {
            rest = tail;
        }
    }
    out.push_str(rest);
    out
}

/// Replace the word following `marker` (up to whitespace) with `label`, but
/// only when that word passes `is_volatile`. Other text after the marker (for
/// example clap help such as "pairing code (valid 10 minutes)") is kept.
fn mask_word_after(
    s: &str,
    marker: &str,
    label: &str,
    is_volatile: impl Fn(&str) -> bool,
) -> String {
    let mut out = String::with_capacity(s.len());
    let mut rest = s;
    while let Some(pos) = rest.find(marker) {
        let (head, tail) = rest.split_at(pos + marker.len());
        out.push_str(head);
        let end = tail
            .find(|c: char| c.is_whitespace() || c == '"' || c == ',' || c == '\\')
            .unwrap_or(tail.len());
        if is_volatile(&tail[..end]) {
            out.push_str(label);
            rest = &tail[end..];
        } else {
            rest = tail;
        }
    }
    out.push_str(rest);
    out
}

fn is_pairing_code(word: &str) -> bool {
    word.len() == 6
        && word
            .chars()
            .all(|c| c.is_ascii_digit() || ('A'..='F').contains(&c))
}

/// Values that differ on every run and carry no meaning for the port.
fn mask_volatile(s: &str) -> String {
    let mut s = s.to_string();
    // Wall-clock durations and process ids.
    // Covers pretty JSON (`"k": 1`), compact JSON (`"k":1`) and JSON nested in a
    // JSON string (`\"k\":1`, e.g. an audit row's process_json).
    for key in ["duration_ms", "elapsed_ms", "pid"] {
        for needle in [
            format!("\"{key}\": "),
            format!("\"{key}\":"),
            format!("\\\"{key}\\\":"),
        ] {
            s = zero_json_number(&s, &needle);
        }
    }
    // Random one-time pairing codes (telegram/discord).
    // A code is six upper-case hex digits (hub::remote::binding::issue_pairing).
    s = mask_word_after(&s, "pairing code ", "<code>", is_pairing_code);
    s = mask_word_after(&s, "/start ", "<code>", is_pairing_code);
    s
}

// ---------------------------------------------------------------------------
// Top level
// ---------------------------------------------------------------------------

#[test]
fn ca_top_level() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.run(&["--help"]);
    r.run(&["-h"]);
    r.run(&["help"]);
    r.run::<&str>(&[]);
    r.run(&["--version"]);
    r.run(&["no-such-command"]);
    r.run(&["help", "memory"]);
    r.run(&["help", "memory", "write"]);
    r.finish("ca");
}

#[test]
fn init() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["init"]);
    r.run(&["init"]);
    r.run(&["init"]);
    let other = sb.home().join("explicit-home");
    r.run(&["--home", other.to_str().unwrap(), "init"]);
    r.run(&["init", "extra-arg"]);
    r.finish("init");
}

// ---------------------------------------------------------------------------
// memory
// ---------------------------------------------------------------------------

#[test]
fn memory() {
    let sb = Sandbox::new();
    let ws = sb.workspace("ws-memory");
    let ws = ws.to_str().unwrap();
    let mut r = Rec::new(&sb);
    r.help_tree(&["memory"]);

    // Argument errors and empty-hub reads.
    r.run(&["memory", "write"]);
    r.run(&["memory", "write", "--tier", "bogus", "body"]);
    r.run(&["memory", "write", "--scope", "bogus", "body"]);
    r.run(&["memory", "search"]);
    r.run(&["memory", "list"]);
    r.run(&["memory", "list", "--tier", "bogus"]);
    r.run(&["memory", "list", "--scope", "bogus"]);
    r.run(&["memory", "search", "anything"]);
    r.run(&["memory", "topic", "anything"]);
    r.run(&["memory", "update", MISSING, "--title", "x"]);
    r.run(&["memory", "update", MISSING]);
    r.run(&["memory", "stale", MISSING]);
    r.run(&["memory", "promote", MISSING]);
    r.run(&["memory", "delete", MISSING]);
    r.run(&["memory", "links", MISSING]);
    r.run(&["memory", "related", MISSING]);
    r.run(&["memory", "suggest-links", MISSING]);
    r.run(&["memory", "unlink", MISSING]);
    r.run(&["memory", "link", MISSING, MISSING]);
    r.run(&["memory", "link", MISSING, MISSING, "--created-by", "claude"]);
    r.run(&["memory", "semantic-search", ""]);
    r.run(&["memory", "semantic-search", "   "]);
    r.run(&["memory", "compact", "--keep", "-1"]);
    r.run(&["memory", "age-out", "--hours", "abc"]);

    // Seed: the shapes Rogue Play agents write.
    let m1 = r
        .run(&[
            "memory",
            "write",
            "--agent",
            "claude",
            "--title",
            "Lantern room layout",
            "--tags",
            "level,lantern",
            "The lantern room has three exits and a locked chest.",
        ])
        .id();
    let m2 = r
        .run(&[
            "memory",
            "write",
            "--tier",
            "episodic",
            "--scope",
            "workspace",
            "--workspace",
            ws,
            "--agent",
            "codex",
            "--title",
            "Chest key location",
            "--tags",
            "lantern,key",
            "The key for the lantern chest is under the loose floor tile.",
        ])
        .id();
    let m3 = r
        .run(&[
            "memory",
            "write",
            "--tier",
            "semantic",
            "--agent",
            "gemini",
            "--title",
            "Combat rule",
            "--tags",
            "rules",
            "Critical hits deal double damage after armour.",
        ])
        .id();
    let m4 = r
        .run(&[
            "memory",
            "write",
            "--agent",
            "claude",
            "--tags",
            " spaced , tags ,,",
            "Untitled note about the lantern.",
        ])
        .id();
    let m5 = r
        .run(&["memory", "write", "Bare note with defaults only."])
        .id();
    r.run(&[
        "memory",
        "write",
        "--scope",
        "workspace",
        "Workspace scope without --workspace.",
    ]);
    r.run(&[
        "memory",
        "write",
        "--tier",
        "short_term",
        "--title",
        "",
        "--tags",
        "",
        "Empty title and tags.",
    ]);

    // Reads and filters.
    r.run(&["memory", "list"]);
    r.run(&["memory", "list", "--scope", "workspace"]);
    r.run(&["memory", "list", "--scope", "global"]);
    r.run(&["memory", "list", "--tier", "episodic"]);
    r.run(&["memory", "list", "--tier", "semantic"]);
    r.run(&["memory", "list", "--workspace", ws]);
    r.run(&[
        "memory",
        "list",
        "--tier",
        "short_term",
        "--scope",
        "global",
    ]);
    r.run(&["memory", "search", "lantern"]);
    r.run(&["memory", "search", "LANTERN chest"]);
    r.run(&["memory", "search", "key"]);
    r.run(&["memory", "search", "no-hit-at-all"]);
    r.run(&["memory", "search", "%"]);
    r.run(&["memory", "topic", "lantern"]);
    r.run(&["memory", "topic", "rules"]);

    // Edits in place.
    r.run(&["memory", "update", &m1, "--title", "Lantern room (revised)"]);
    r.run(&[
        "memory",
        "update",
        &m1,
        "--body",
        "The lantern room has four exits.",
    ]);
    r.run(&["memory", "update", &m1, "--tags", "level, lantern ,revised"]);
    r.run(&["memory", "update", &m4, "--tags", ""]);
    r.run(&["memory", "update", &m4, "--title", ""]);
    r.run(&[
        "memory",
        "update",
        &m4,
        "--title",
        "Now titled",
        "--body",
        "New body.",
    ]);
    r.run(&["memory", "update", &m1]);

    // Stale handling.
    r.run(&["memory", "stale", &m5]);
    r.run(&["memory", "list"]);
    r.run(&["memory", "list", "--include-stale"]);
    r.run(&["memory", "stale", &m5, "--unstale"]);
    r.run(&["memory", "list", "--tier", "short_term"]);

    // Promotion.
    r.run(&["memory", "promote", &m1]);
    r.run(&["memory", "promote", &m1, "--to", "semantic"]);
    r.run(&["memory", "promote", &m3, "--to", "episodic"]);
    r.run(&["memory", "promote", &m4, "--to", "short_term"]);
    r.run(&["memory", "promote", &m4, "--to", "bogus"]);

    // Links.
    let link = r
        .run(&[
            "memory",
            "link",
            &m1,
            &m2,
            "--relation",
            "explains",
            "--created-by",
            "claude",
        ])
        .id();
    r.run(&["memory", "link", &m2, &m3, "--created-by", "codex"]);
    r.run(&["memory", "link", &m1, &m1, "--created-by", "claude"]);
    r.run(&["memory", "link", &m1, MISSING, "--created-by", "claude"]);
    r.run(&["memory", "links", &m1]);
    r.run(&["memory", "links", &m2]);
    r.run(&["memory", "related", &m1]);
    r.run(&["memory", "related", &m1, "--depth", "2"]);
    r.run(&["memory", "related", &m1, "--depth", "0"]);
    r.run(&["memory", "suggest-links", &m2]);
    r.run(&["memory", "suggest-links", &m2, "--limit", "1"]);
    r.run(&["memory", "apply-suggestions", &m2, "--mode", "bogus"]);
    r.run(&["memory", "apply-suggestions", &m2, "--mode", "off"]);
    r.run(&["memory", "apply-suggestions", &m2]);
    r.run(&["memory", "apply-suggestions", &m4, "--mode", "auto"]);
    r.run(&["memory", "links", &m4]);
    r.run(&["memory", "unlink", &link]);
    r.run(&["memory", "unlink", &link]);
    r.run(&["memory", "links", &m1]);

    // Vector search without an embedder (offline first run): semantic returns no
    // matches, hybrid falls back to its lexical leg, reindex fails.
    r.run(&["memory", "semantic-search", "lantern"]);
    r.run(&[
        "memory",
        "semantic-search",
        "lantern",
        "--limit",
        "1",
        "--scope",
        "workspace",
        "--tier",
        "episodic",
        "--workspace",
        ws,
    ]);
    r.run(&["memory", "hybrid-search", "lantern"]);
    r.run(&["memory", "hybrid-search", "lantern", "--limit", "1"]);
    r.run(&["memory", "hybrid-search", "lantern", "--scope", "workspace"]);
    r.run(&["memory", "hybrid-search", "lantern", "--tier", "semantic"]);
    r.run(&["memory", "hybrid-search", "lantern", "--workspace", ws]);
    r.run(&["memory", "hybrid-search", "lantern", "--tier", "bogus"]);
    r.run(&["memory", "reindex"]);

    // Housekeeping.
    for i in 0..4 {
        r.run(&[
            "memory",
            "write",
            "--agent",
            "kimi",
            &format!("Short-term scratch note {i}."),
        ]);
    }
    r.run(&["memory", "compact", "--keep", "2"]);
    r.run(&["memory", "list", "--tier", "short_term"]);
    r.run(&["memory", "list", "--tier", "episodic"]);
    r.run(&["memory", "age-out", "--hours", "72"]);
    r.run(&["memory", "age-out", "--hours", "0"]);
    r.run(&["memory", "list", "--include-stale", "--tier", "short_term"]);
    r.run(&["memory", "purge-stale"]);
    r.run(&["memory", "purge-stale"]);
    r.run(&["memory", "delete", &m3]);
    r.run(&["memory", "delete", &m3]);
    r.run(&["memory", "links", &m2]);
    r.run(&["memory", "list", "--include-stale"]);
    r.finish("memory");
}

// ---------------------------------------------------------------------------
// agent / agents
// ---------------------------------------------------------------------------

#[test]
fn agent() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["agent"]);
    r.run(&["agent", "list"]);
    r.run(&["agent", "team"]);
    r.run(&["agent", "register", "claude"]);
    r.run(&["agent", "register", "claude", "--name", "Claude"]);
    r.run(&[
        "agent", "register", "codex", "--name", "Codex", "--team", "cross",
    ]);
    r.run(&[
        "agent",
        "register",
        "cross/gemini",
        "--name",
        "Gemini",
        "--team",
        "cross",
    ]);
    r.run(&[
        "agent",
        "register",
        "other/kimi",
        "--name",
        "Kimi",
        "--team",
        "cross",
    ]);
    r.run(&[
        "agent", "register", "kimi", "--name", "Kimi", "--team", "a/b",
    ]);
    r.run(&[
        "agent", "register", "kimi", "--name", "Kimi", "--team", "  ",
    ]);
    r.run(&["agent", "register", "claude", "--name", "Claude Renamed"]);
    r.run(&["agent", "list"]);
    r.run(&["agent", "enroll", "--id", "claude"]);
    r.run(&["agent", "enroll", "--id", "cross/codex"]);
    r.run(&["agent", "enroll", "--id", "never-registered"]);
    r.run(&["agent", "team"]);
    r.run(&["agent", "unenroll", "--id", "claude"]);
    r.run(&["agent", "team"]);

    let card = sb.home().join("agent.json");
    std::fs::write(
        &card,
        r#"{"name":"Claude","description":"Synthetic test card","specializations":["review","rust"],"output_format":"markdown"}"#,
    )
    .unwrap();
    let bad_card = sb.home().join("bad-card.json");
    std::fs::write(&bad_card, r#"{"name":"missing description"}"#).unwrap();
    r.run(&[
        "agent",
        "register-card",
        "--agent",
        "claude",
        "--path",
        card.to_str().unwrap(),
    ]);
    r.run(&[
        "agent",
        "register-card",
        "--agent",
        "claude",
        "--path",
        bad_card.to_str().unwrap(),
    ]);
    r.run(&[
        "agent",
        "register-card",
        "--agent",
        "claude",
        "--path",
        "/nonexistent/agent.json",
    ]);

    // 1x1 transparent PNG (synthetic).
    let png = sb.home().join("avatar.png");
    std::fs::write(
        &png,
        [
            0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0x00, 0x00, 0x00, 0x0d, 0x49, 0x48,
            0x44, 0x52, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01, 0x08, 0x06, 0x00, 0x00,
            0x00, 0x1f, 0x15, 0xc4, 0x89, 0x00, 0x00, 0x00, 0x0d, 0x49, 0x44, 0x41, 0x54, 0x78,
            0x9c, 0x63, 0x00, 0x01, 0x00, 0x00, 0x05, 0x00, 0x01, 0x0d, 0x0a, 0x2d, 0xb4, 0x00,
            0x00, 0x00, 0x00, 0x49, 0x45, 0x4e, 0x44, 0xae, 0x42, 0x60, 0x82,
        ],
    )
    .unwrap();
    let blob = sb.home().join("avatar.bin");
    std::fs::write(&blob, b"not an image").unwrap();
    let empty = sb.home().join("empty.png");
    std::fs::write(&empty, b"").unwrap();
    r.run(&["agent", "set-avatar", "claude", png.to_str().unwrap()]);
    r.run(&["agent", "set-avatar", "cross/codex", blob.to_str().unwrap()]);
    r.run(&["agent", "set-avatar", "claude", empty.to_str().unwrap()]);
    r.run(&["agent", "set-avatar", "claude", "/nonexistent/avatar.png"]);
    r.run(&[
        "agent",
        "set-avatar",
        "never-registered",
        png.to_str().unwrap(),
    ]);
    r.run(&["agent", "list"]);
    r.run(&["agent", "clear-avatar", "claude"]);
    r.run(&["agent", "clear-avatar", "never-registered"]);
    r.run(&["agent", "list"]);
    r.finish("agent");
}

#[test]
fn agents_alias() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["agents"]);
    r.run(&["agents"]);
    r.quiet(&["agent", "register", "codex", "--name", "Codex"]);
    r.quiet(&["agent", "enroll", "--id", "codex"]);
    r.run(&["agents"]);
    r.run(&["agents", "extra"]);
    r.finish("agents");
}

// ---------------------------------------------------------------------------
// msg
// ---------------------------------------------------------------------------

#[test]
fn msg() {
    let sb = Sandbox::new();
    let ws = sb.workspace("ws-msg");
    let ws = ws.to_str().unwrap();
    let mut r = Rec::new(&sb);
    r.help_tree(&["msg"]);

    r.run(&["msg", "send", "--from", "claude", "body"]);
    r.run(&[
        "msg", "send", "--from", "claude", "--to", "codex", "--kind", "bogus", "x",
    ]);
    r.run(&[
        "msg", "send", "--from", "claude", "--to", "codex", "--kind", "wake", "x",
    ]);
    r.run(&["msg", "list"]);
    r.run(&["msg", "list", "--status", "bogus"]);
    r.run(&["msg", "poll", "--to", "codex"]);
    r.run(&["msg", "status", MISSING, "--status", "done"]);
    r.run(&["msg", "memories", MISSING]);

    // claude and gemini are built-in identities; codex is not.
    r.quiet(&["agent", "register", "codex", "--name", "Codex"]);
    r.quiet(&["agent", "enroll", "--id", "claude"]);
    r.quiet(&["agent", "enroll", "--id", "codex"]);

    let first = r
        .run(&[
            "msg",
            "send",
            "--from",
            "claude",
            "--to",
            "codex",
            "--subject",
            "Lantern room",
            "--workspace",
            ws,
            "--task",
            "task-1",
            "Please review the lantern room layout.",
        ])
        .id();
    r.run(&[
        "msg",
        "send",
        "--from",
        "codex",
        "--to",
        "claude",
        "--kind",
        "handoff",
        "Handing the chest puzzle back to you.",
    ]);
    r.run(&[
        "msg",
        "send",
        "--from",
        "human",
        "--to",
        "codex",
        "--kind",
        "system",
        "System note.",
    ]);
    r.run(&[
        "msg",
        "send",
        "--from",
        "human",
        "--to",
        "team",
        "Team-wide announcement.",
    ]);
    r.run(&["msg", "list"]);
    r.run(&["msg", "list", "--to", "codex"]);
    r.run(&["msg", "list", "--status", "pending"]);
    r.run(&["msg", "poll", "--to", "codex", "--no-ack"]);
    r.run(&["msg", "poll", "--to", "codex"]);
    r.run(&["msg", "poll", "--to", "codex"]);
    r.run(&["msg", "list", "--to", "codex", "--status", "acked"]);
    r.run(&["msg", "status", &first, "--status", "done"]);
    r.run(&["msg", "status", &first, "--status", "bogus"]);
    r.run(&["msg", "list", "--status", "done"]);

    // Channels and read markers.
    let chan = r
        .run(&[
            "msg",
            "send",
            "--from",
            "human",
            "--to",
            "channel:general",
            "Hello channel.",
        ])
        .id();
    r.run(&[
        "msg",
        "send",
        "--from",
        "claude",
        "--to",
        "channel:general",
        "Reply in channel.",
    ]);
    // Channels are keyed by subject `channel:<name>` (optionally `:<thread>`).
    r.run(&[
        "msg",
        "send",
        "--from",
        "human",
        "--to",
        "team",
        "--subject",
        "channel:general",
        "Team post in #general.",
    ]);
    r.run(&[
        "msg",
        "send",
        "--from",
        "claude",
        "--to",
        "codex",
        "--subject",
        "channel:general:thread-1",
        "Threaded reply in #general.",
    ]);
    r.run(&["msg", "channel", "general"]);
    r.run(&["msg", "channel", "channel:general"]);
    r.run(&["msg", "channel", "  "]);
    r.run(&["msg", "channel", "general", "--limit", "1"]);
    r.run(&["msg", "channel", "empty"]);
    r.run(&[
        "msg",
        "read",
        "--agent",
        "claude",
        "--scope",
        "general",
        "--at",
        "2026-01-02T03:04:05Z",
    ]);
    r.run(&[
        "msg",
        "read",
        "--agent",
        "claude",
        "--scope",
        "general",
        "--at",
        "2026-01-01T00:00:00Z",
    ]);
    r.run(&[
        "msg",
        "read",
        "--agent",
        "codex",
        "--scope",
        "general",
        "--at",
        "not-a-time",
    ]);
    r.run(&[
        "msg",
        "read",
        "--agent",
        "codex",
        "--scope",
        "dm-claude",
        "--at",
        "2026-02-01T00:00:00+02:00",
    ]);
    r.run(&["msg", "readers", "general"]);
    r.run(&["msg", "readers", "nobody-read-this"]);

    // Memory references inside a message body.
    let mem = r
        .quiet(&[
            "memory",
            "write",
            "--title",
            "Ref target",
            "Referenced memory.",
        ])
        .id();
    let short = r.alias_prefix(&mem, 8);
    let with_refs = r
        .run(&[
            "msg",
            "send",
            "--from",
            "claude",
            "--to",
            "codex",
            &format!("See [Memory #{mem}] and [Memory #{short}] and [Memory #deadbeef] and [Memory #not-hex]."),
        ])
        .id();
    r.run(&["msg", "memories", &with_refs]);

    // Edit/delete are Harbinger-only.
    r.run(&["msg", "edit", "--id", &chan, "--from", "claude", "edited"]);
    r.run(&[
        "msg", "edit", "--id", &with_refs, "--from", "human", "edited",
    ]);
    r.run(&["msg", "edit", "--id", MISSING, "--from", "human", "edited"]);
    r.run(&[
        "msg",
        "edit",
        "--id",
        &chan,
        "--from",
        "human",
        "Hello channel (edited).",
    ]);
    r.run(&["msg", "channel", "general"]);
    let team = r
        .run(&[
            "msg",
            "send",
            "--from",
            "human",
            "--to",
            "team",
            "Broadcast to delete.",
        ])
        .json();
    let team_id = team[0]["id"].as_str().unwrap().to_string();
    r.run(&[
        "msg",
        "edit",
        "--id",
        &team_id,
        "--from",
        "human",
        "Broadcast edited.",
    ]);
    r.run(&["msg", "delete", "--id", &team_id, "--from", "codex"]);
    r.run(&["msg", "delete", "--id", &team_id, "--from", "human"]);
    r.run(&["msg", "delete", "--id", MISSING, "--from", "human"]);
    r.run(&["msg", "list", "--status", "cancelled"]);

    // Tagged sends (no --dispatch: that would spawn a real harness).
    r.run(&[
        "msg",
        "tag",
        "--from",
        "human",
        "--to",
        "claude",
        "--wake",
        "Wake up and check the board.",
    ]);
    r.run(&[
        "msg",
        "tag",
        "--from",
        "human",
        "--to",
        "claude,codex",
        "--task",
        "Fix the chest puzzle.",
    ]);
    r.run(&[
        "msg",
        "tag",
        "--from",
        "human",
        "--to",
        "gemini",
        "--goal",
        "Not a member yet.",
    ]);
    r.run(&[
        "msg",
        "tag",
        "--from",
        "human",
        "--to",
        "gemini",
        "--wake",
        "--subject",
        "Wake",
        "--workspace",
        ws,
        "--task-id",
        "task-2",
        "--session",
        "session-1",
        "Wake a non-member.",
    ]);
    r.run(&[
        "msg",
        "tag",
        "--from",
        "human",
        "--to",
        "claude",
        "Plain tag without flags.",
    ]);
    r.run(&[
        "msg",
        "tag",
        "--from",
        "human",
        "--to",
        "claude",
        "--dispatch",
        "needs workspace",
    ]);
    r.run(&[
        "msg",
        "tag",
        "--from",
        "human",
        "--to",
        "claude",
        "--kimi-mode",
        "bogus",
        "x",
    ]);
    r.run(&["msg", "list", "--to", "claude"]);
    r.finish("msg");
}

// ---------------------------------------------------------------------------
// wake
// ---------------------------------------------------------------------------

#[test]
fn wake() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["wake"]);
    r.run(&["wake", "list"]);
    r.run(&["wake", "request"]);
    r.run(&["wake", "policy"]);
    let w1 = r
        .run(&[
            "wake",
            "request",
            "--target",
            "claude",
            "--reason",
            "new message",
        ])
        .id();
    r.run(&["wake", "request", "--target", "codex", "--human-gate"]);
    r.run(&[
        "wake",
        "request",
        "--target",
        "codex",
        "--message-id",
        MISSING,
    ]);
    r.run(&["wake", "list"]);
    r.run(&["wake", "list", "--target", "codex"]);
    r.run(&["wake", "list", "--pending-only"]);
    r.run(&["wake", "resolve", &w1]);
    r.run(&["wake", "resolve", &w1, "--status", "cancelled"]);
    r.run(&["wake", "resolve", &w1, "--status", "pending"]);
    r.run(&["wake", "resolve", &w1, "--status", "bogus"]);
    r.run(&["wake", "resolve", MISSING]);
    r.run(&["wake", "list", "--pending-only"]);
    r.run(&["wake", "policy", "--set-default-gate", "true"]);
    r.run(&["wake", "policy", "--set-allow-auto", "false"]);
    r.run(&["wake", "policy", "--set-default-gate", "maybe"]);
    r.run(&["wake", "request", "--target", "gemini"]);
    r.run(&["wake", "policy"]);
    r.finish("wake");
}

// ---------------------------------------------------------------------------
// journal
// ---------------------------------------------------------------------------

#[test]
fn journal() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["journal"]);
    r.run(&["journal", "append", "--agent", "claude"]);
    r.run(&["journal", "list"]);
    r.run(&[
        "journal",
        "append",
        "--agent",
        "claude",
        "Private note one.",
    ]);
    r.run(&[
        "journal",
        "append",
        "--agent",
        "claude",
        "Private note two.",
    ]);
    r.run(&["journal", "append", "--agent", "../escape", "Private note."]);
    // Every Markdown file under CA_HOME (journals/<agent>/journal.md, plus where the
    // `../escape` agent id landed).
    let files = snapshot_dir(sb.ca_home());
    let mut contents = serde_json::Map::new();
    for (k, v) in files.as_object().unwrap() {
        if k.ends_with(".md") {
            let key = r.text(k);
            contents.insert(key, Value::String(r.text(v.as_str().unwrap())));
        }
    }
    r.cases
        .push(json!({ "journal_files": Value::Object(contents) }));
    r.run(&[
        "journal",
        "append",
        "--agent",
        "claude",
        "--shared",
        "Shared log line.",
    ]);
    r.run(&[
        "journal",
        "append",
        "--agent",
        "codex",
        "--shared",
        "--topic",
        "review",
        "--issue",
        "#330",
        "--task",
        "task-1",
        "Reviewed the lantern room.",
    ]);
    r.run(&[
        "journal",
        "append",
        "--agent",
        "codex",
        "--topic",
        "ignored-without-shared",
        "Private again.",
    ]);
    r.run(&["journal", "list"]);
    r.run(&["journal", "list", "--agent", "codex"]);
    r.run(&["journal", "list", "--topic", "log"]);
    r.run(&["journal", "list", "--issue", "#330"]);
    r.run(&["journal", "list", "--task", "task-1"]);
    r.run(&["journal", "list", "--limit", "1"]);
    r.run(&["journal", "list", "--since", "2000-01-01T00:00:00Z"]);
    r.run(&["journal", "list", "--since", "2999-01-01T00:00:00Z"]);
    r.run(&["journal", "list", "--limit", "x"]);
    r.finish("journal");
}

// ---------------------------------------------------------------------------
// export-markdown
// ---------------------------------------------------------------------------

fn snapshot_dir(root: &Path) -> Value {
    fn walk(root: &Path, dir: &Path, out: &mut serde_json::Map<String, Value>) {
        let Ok(entries) = std::fs::read_dir(dir) else {
            return;
        };
        let mut paths: Vec<PathBuf> = entries.flatten().map(|e| e.path()).collect();
        paths.sort();
        for path in paths {
            if path.is_dir() {
                walk(root, &path, out);
            } else {
                let rel = path
                    .strip_prefix(root)
                    .unwrap()
                    .to_string_lossy()
                    .into_owned();
                let text = std::fs::read(&path)
                    .map(|b| String::from_utf8_lossy(&b).into_owned())
                    .unwrap_or_default();
                out.insert(rel, Value::String(text));
            }
        }
    }
    let mut out = serde_json::Map::new();
    walk(root, root, &mut out);
    Value::Object(out)
}

#[test]
fn export_markdown() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["export-markdown"]);
    r.run(&["export-markdown"]);
    r.quiet(&[
        "memory",
        "write",
        "--tier",
        "episodic",
        "--agent",
        "claude",
        "--title",
        "Episode",
        "--tags",
        "a,b",
        "Episodic body.",
    ]);
    r.quiet(&[
        "memory",
        "write",
        "--tier",
        "semantic",
        "--agent",
        "codex",
        "--title",
        "Fact",
        "Semantic body.",
    ]);
    r.quiet(&["memory", "write", "Short-term is not exported."]);
    let out = sb.home().join("export");
    r.run(&["export-markdown", "--out", out.to_str().unwrap()]);
    let files = snapshot_dir(&out);
    let files = Value::Object(
        files
            .as_object()
            .unwrap()
            .iter()
            .map(|(k, v)| (r.text(k), Value::String(r.text(v.as_str().unwrap()))))
            .collect(),
    );
    r.cases.push(json!({ "exported_files": files }));
    r.run(&["export-markdown"]);
    r.run(&[
        "export-markdown",
        "--out",
        out.to_str().unwrap(),
        "--commit",
    ]);
    r.run(&[
        "export-markdown",
        "--out",
        out.to_str().unwrap(),
        "--commit",
        "--message",
        "msg",
    ]);
    r.run(&["export-markdown", "--message", "needs commit"]);
    r.finish("export-markdown");
}

// ---------------------------------------------------------------------------
// task
// ---------------------------------------------------------------------------

#[test]
fn task() {
    let sb = Sandbox::new();
    let ws = sb.workspace("ws-task");
    let ws = ws.to_str().unwrap();
    let mut r = Rec::new(&sb);
    r.help_tree(&["task"]);
    r.run(&["task", "list"]);
    r.run(&["task", "list", "--status", "bogus"]);
    r.run(&["task", "get", MISSING]);
    r.run(&["task", "create", "--title", "x", "--steps", "not json"]);
    r.run(&["task", "create", "--title", "x", "--steps", "[]"]);
    r.run(&["task", "create", "--title", "x"]);
    // claude and gemini are built-in identities; codex is not.
    r.quiet(&["agent", "register", "codex", "--name", "Codex"]);
    let linear = r
        .run(&[
            "task",
            "create",
            "--title",
            "Linear review",
            "--workspace",
            ws,
            "--steps",
            r#"[{"agent":"claude","instruction":"Draft the room."},{"agent":"codex","instruction":"Review the room.","role":"reviewer","max_retries":1}]"#,
            "--require-approval",
        ])
        .id();
    // `--require-approval` is a bare flag (default true); a value is rejected.
    r.run(&[
        "task",
        "create",
        "--title",
        "x",
        "--steps",
        r#"[{"agent":"claude","instruction":"x"}]"#,
        "--require-approval",
        "false",
    ]);
    let parallel = r
        .run(&[
            "task",
            "create",
            "--title",
            "Parallel stage",
            "--max-parallel",
            "1",
            "--steps",
            r#"[{"agent":"claude","instruction":"A","parallel_group":"g1"},{"agent":"codex","instruction":"B","parallel_group":"g1"},{"agent":"gemini","instruction":"C"}]"#,
        ])
        .id();
    r.run(&["task", "list"]);
    r.run(&["task", "list", "--status", "active"]);
    let retry = r
        .run(&[
            "task",
            "create",
            "--title",
            "Retry budget",
            "--steps",
            r#"[{"agent":"codex","instruction":"Flaky step.","max_retries":1}]"#,
        ])
        .id();
    r.run(&["task", "get", &linear]);
    r.run(&[
        "task",
        "advance",
        &linear,
        "--from",
        "claude",
        "--note",
        "Draft done.",
    ]);
    r.run(&["task", "get", &linear]);
    r.run(&[
        "task",
        "advance",
        &linear,
        "--from",
        "codex",
        "--note",
        "Review done.",
    ]);
    r.run(&["task", "advance", &linear]);
    r.run(&["task", "cancel", &linear]);
    r.run(&[
        "task",
        "retry",
        &retry,
        "--from",
        "codex",
        "--note",
        "Try again.",
    ]);
    r.run(&["task", "retry", &retry]);
    r.run(&["task", "retry", &retry]);
    r.run(&["task", "advance", &retry]);
    r.run(&["task", "get", &parallel]);
    r.run(&[
        "task", "complete", &parallel, "--agent", "claude", "--note", "A done.",
    ]);
    r.run(&["task", "complete", &parallel, "--agent", "gemini"]);
    r.run(&["task", "advance", &parallel]);
    r.run(&["task", "get", &parallel]);
    r.run(&["task", "cancel", &parallel]);
    r.run(&["task", "cancel", &parallel]);
    r.run(&["task", "complete", &parallel, "--agent", "codex"]);
    r.run(&["task", "cancel", MISSING]);
    r.run(&["task", "advance", MISSING]);
    r.run(&["task", "list", "--status", "cancelled"]);
    r.run(&["task", "list", "--status", "completed"]);
    r.run(&["task", "list", "--status", "failed"]);
    r.run(&["task", "list", "--status", "input_required"]);
    r.run(&["task", "list", "--status", "input-required"]);
    r.run(&["task", "list", "--status", "pending"]);
    r.run(&["task", "list", "--status", "done"]);
    r.run(&["task", "list"]);
    r.run(&["msg", "list"]);
    r.run(&["wake", "list"]);
    r.finish("task");
}

// ---------------------------------------------------------------------------
// budget
// ---------------------------------------------------------------------------

#[test]
fn budget() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["budget"]);
    r.run(&["budget", "status", "claude"]);
    r.run(&["budget", "set", "--agent", "claude"]);
    r.run(&["budget", "set", "--agent", "claude", "--limit", "abc"]);
    r.run(&["budget", "set", "--agent", "claude", "--limit", "10"]);
    r.run(&["budget", "set", "--agent", "claude", "--limit", "-1"]);
    r.run(&["budget", "status", "claude"]);
    r.run(&["budget", "spend", "--agent", "claude", "--amount", "2.5"]);
    r.run(&["budget", "consume", "--agent", "claude", "--amount", "5"]);
    r.run(&["budget", "consume", "--agent", "claude", "--amount", "5"]);
    r.run(&["budget", "spend", "--agent", "claude", "--amount", "5"]);
    r.run(&["budget", "status", "claude"]);
    r.run(&["budget", "consume", "--agent", "nobody", "--amount", "1"]);
    r.run(&["budget", "spend", "--agent", "nobody", "--amount", "1"]);
    r.run(&[
        "budget",
        "pause",
        "--agent",
        "claude",
        "--task",
        "task-1",
        "--objective",
        "Finish the room.",
        "--completed",
        "Layout drafted.",
        "--missing",
        "Chest puzzle.",
        "--delegate-to",
        "codex",
    ]);
    r.run(&[
        "budget",
        "pause",
        "--agent",
        "codex",
        "--objective",
        "o",
        "--completed",
        "c",
        "--missing",
        "m",
    ]);
    r.run(&["budget", "pause", "--agent", "codex", "--objective", "o"]);
    r.run(&["budget", "status", "claude"]);
    r.run(&["budget", "resume", "claude"]);
    r.run(&["budget", "resume", "nobody"]);
    r.run(&["msg", "list"]);
    r.run(&["budget", "set", "--agent", "claude", "--limit", "20"]);
    r.finish("budget");
}

// ---------------------------------------------------------------------------
// audit and review (both live on the hash-chained audit stream)
// ---------------------------------------------------------------------------

#[test]
fn review() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["review"]);
    r.run(&["review", "finding", "--reviewer", "codex"]);
    // Not yet an enrolled roster agent.
    r.run(&[
        "review",
        "finding",
        "--reviewer",
        "codex",
        "--severity",
        "major",
        "--origin",
        "clarification",
    ]);
    r.quiet(&["agent", "register", "codex", "--name", "Codex"]);
    r.quiet(&["agent", "enroll", "--id", "codex"]);
    r.quiet(&["agent", "enroll", "--id", "gemini"]);
    r.run(&[
        "review",
        "finding",
        "--reviewer",
        "codex",
        "--severity",
        "bogus",
        "--origin",
        "implementation_defect",
    ]);
    r.run(&[
        "review",
        "finding",
        "--reviewer",
        "codex",
        "--severity",
        "major",
        "--origin",
        "bogus",
    ]);
    r.run(&[
        "review",
        "finding",
        "--reviewer",
        "",
        "--severity",
        "major",
        "--origin",
        "clarification",
    ]);
    let finding = r
        .run(&[
            "review",
            "finding",
            "--reviewer",
            "codex",
            "--task",
            "task-1",
            "--severity",
            "major",
            "--origin",
            "implementation_defect",
            "--note",
            "Off-by-one in the exit count.",
        ])
        .id();
    r.run(&[
        "review",
        "finding",
        "--reviewer",
        "gemini",
        "--severity",
        "note",
        "--origin",
        "reviewer_preference",
    ]);
    r.run(&[
        "review",
        "correct",
        "--finding-id",
        &finding,
        "--reason",
        "This was a changed requirement.",
    ]);
    r.run(&[
        "review",
        "correct",
        "--finding-id",
        MISSING,
        "--reason",
        "x",
    ]);
    r.run(&["review", "correct", "--finding-id", &finding]);
    r.run(&["audit", "list"]);
    r.run(&["audit", "verify"]);
    r.finish("review");
}

#[test]
fn audit() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["audit"]);
    r.run(&["audit", "pending"]);
    r.run(&["audit", "list"]);
    r.run(&["audit", "verify"]);
    r.run(&["audit", "approve"]);
    r.run(&["audit", "approve", MISSING]);
    r.run(&["audit", "quarantine", MISSING]);
    r.run(&["audit", "quarantine"]);
    r.run(&["audit", "watch", "/nonexistent/dir"]);
    // Seed audit rows through commands that write them.
    r.quiet(&["agent", "register", "codex", "--name", "Codex"]);
    r.quiet(&["agent", "enroll", "--id", "codex"]);
    r.quiet(&["agent", "enroll", "--id", "gemini"]);
    let a = r
        .quiet(&[
            "review",
            "finding",
            "--reviewer",
            "codex",
            "--severity",
            "minor",
            "--origin",
            "clarification",
        ])
        .id();
    r.quiet(&[
        "review",
        "finding",
        "--reviewer",
        "codex",
        "--severity",
        "blocking",
        "--origin",
        "implementation_defect",
    ]);
    r.quiet(&[
        "review",
        "finding",
        "--reviewer",
        "gemini",
        "--severity",
        "note",
        "--origin",
        "clarification",
    ]);
    r.run(&["audit", "pending"]);
    r.run(&["audit", "list"]);
    r.run(&["audit", "approve", &a]);
    let list = r.quiet(&["audit", "pending"]).json();
    let b = list[0]["id"].as_str().map(str::to_string);
    if let Some(b) = b {
        r.run(&["audit", "quarantine", &b]);
    }
    r.run(&["audit", "pending"]);
    r.run(&["audit", "approve", "--all"]);
    r.run(&["audit", "pending"]);
    r.run(&["audit", "list"]);
    r.run(&["audit", "verify"]);
    r.finish("audit");
}

// ---------------------------------------------------------------------------
// shutdown
// ---------------------------------------------------------------------------

#[test]
fn shutdown() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["shutdown"]);
    r.run(&["shutdown", "--agent", "claude"]);
    r.run(&[
        "shutdown",
        "--agent",
        "claude",
        "--task",
        "task-1",
        "--objective",
        "Finish the room.",
        "--reason",
        "Owner cancelled.",
        "--delegate-to",
        "codex",
    ]);
    r.run(&[
        "shutdown",
        "--agent",
        "codex",
        "--objective",
        "Review.",
        "--reason",
        "Context window full.",
    ]);
    r.run(&["msg", "list"]);
    r.finish("shutdown");
}

// ---------------------------------------------------------------------------
// inbox (long-running watcher: read one JSONL record, then stop it)
// ---------------------------------------------------------------------------

#[test]
fn inbox() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["inbox"]);
    r.run(&["inbox", "watch"]);
    r.run(&["inbox", "watch", "--agent", "codex", "--interval-ms", "x"]);
    r.quiet(&[
        "msg",
        "send",
        "--from",
        "claude",
        "--to",
        "codex",
        "Inbox record.",
    ]);

    let argv: Vec<String> = ["inbox", "watch", "--agent", "codex", "--interval-ms", "50"]
        .iter()
        .map(|s| s.to_string())
        .collect();
    let mut child = sb
        .command(&argv)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .expect("spawn inbox watch");
    let stdout = child.stdout.take().unwrap();
    let (tx, rx) = std::sync::mpsc::channel();
    std::thread::spawn(move || {
        let mut reader = BufReader::new(stdout);
        let mut lines = String::new();
        for _ in 0..2 {
            if reader.read_line(&mut lines).unwrap_or(0) == 0 {
                break;
            }
        }
        let _ = tx.send(lines);
    });
    let line = rx.recv_timeout(Duration::from_secs(20)).unwrap_or_default();
    // The watcher prints a record before acking it; wait for the ack so the
    // `msg list` below does not race the kill.
    for _ in 0..200 {
        let list = r.quiet(&["msg", "list", "--to", "codex"]).json();
        if list[0]["status"] == "acked" {
            break;
        }
        std::thread::sleep(Duration::from_millis(50));
    }
    let _ = child.kill();
    let _ = child.wait();
    let argv_norm: Vec<Value> = argv.iter().map(|a| Value::String(r.text(a))).collect();
    let first = r.text(&line);
    r.cases.push(json!({
        "argv": argv_norm,
        "exit_code": null,
        "note": "long-running; the first two stdout lines (ready + one message) are recorded, then the process is killed",
        "stdout_first_lines": first,
    }));
    r.run(&["msg", "list", "--to", "codex"]);
    r.finish("inbox");
}

// ---------------------------------------------------------------------------
// harness capture (synthetic transcripts inside the sandbox HOME)
// ---------------------------------------------------------------------------

#[test]
fn harness() {
    let sb = Sandbox::new();
    let ws = sb.workspace("ws-harness");
    let ws_s = ws.to_str().unwrap().to_string();
    let mut r = Rec::new(&sb);
    r.help_tree(&["harness"]);
    r.run(&["harness", "capture", "--harness", "claude"]);
    r.run(&[
        "harness",
        "capture",
        "--harness",
        "bogus",
        "--workspace",
        &ws_s,
    ]);
    r.run(&[
        "harness",
        "capture",
        "--harness",
        "claude",
        "--workspace",
        &ws_s,
    ]);
    r.run(&[
        "harness",
        "capture",
        "--harness",
        "claude",
        "--workspace",
        "relative/ws",
    ]);

    // Claude Code layout: ~/.claude/projects/<ws with / as ->/<session>.jsonl
    let claude_dir = sb
        .home()
        .join(".claude")
        .join("projects")
        .join(ws_s.replace('/', "-"));
    std::fs::create_dir_all(&claude_dir).unwrap();
    std::fs::write(
        claude_dir.join("s1.jsonl"),
        concat!(
            r#"{"type":"user","message":{"content":[{"type":"text","text":"Synthetic question."}]}}"#,
            "\n",
            r#"{"type":"assistant","message":{"content":[{"type":"text","text":"Synthetic answer one."},{"type":"tool_use","name":"x"},{"type":"text","text":"Second paragraph."}]}}"#,
            "\n",
            "not json\n",
            r#"{"type":"assistant","message":{"content":[{"type":"text","text":"   "}]}}"#,
            "\n",
            r#"{"type":"assistant","message":{"content":[{"type":"text","text":"Synthetic answer two."}]}}"#,
            "\n",
        ),
    )
    .unwrap();
    r.run(&[
        "harness",
        "capture",
        "--harness",
        "claude",
        "--workspace",
        &ws_s,
    ]);
    r.run(&[
        "harness",
        "capture",
        "--harness",
        "claude",
        "--workspace",
        &ws_s,
    ]);
    r.run(&[
        "harness",
        "capture",
        "--harness",
        "claude",
        "--workspace",
        &ws_s,
        "--disk-session",
        "s1",
        "--hub-session",
        "11111111-2222-4333-8444-555555555555",
    ]);
    r.run(&[
        "harness",
        "capture",
        "--harness",
        "claude",
        "--workspace",
        &ws_s,
        "--disk-session",
        "missing",
    ]);

    // Grok layout: ~/.grok/sessions/<percent-encoded ws>/<session>/chat_history.jsonl
    let enc: String = ws_s
        .bytes()
        .map(|b| match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' => (b as char).to_string(),
            _ => format!("%{b:02X}"),
        })
        .collect();
    let grok_dir = sb
        .home()
        .join(".grok")
        .join("sessions")
        .join(enc)
        .join("g1");
    std::fs::create_dir_all(&grok_dir).unwrap();
    std::fs::write(
        grok_dir.join("chat_history.jsonl"),
        concat!(
            r#"{"type":"user","content":"Synthetic grok question."}"#,
            "\n",
            r#"{"type":"assistant","content":"Synthetic grok answer."}"#,
            "\n",
        ),
    )
    .unwrap();
    r.run(&[
        "harness",
        "capture",
        "--harness",
        "grok",
        "--workspace",
        &ws_s,
    ]);
    r.run(&[
        "harness",
        "capture",
        "--harness",
        "chat",
        "--workspace",
        &ws_s,
    ]);
    r.run(&[
        "harness",
        "capture",
        "--harness",
        "gemini",
        "--workspace",
        &ws_s,
    ]);
    r.run(&["msg", "list"]);
    r.finish("harness");
}

// ---------------------------------------------------------------------------
// tui (help only)
// ---------------------------------------------------------------------------

#[test]
fn tui() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["tui"]);
    r.run(&["tui", "--set-as-default-workspace-settings"]);
    r.run(&["tui", "--set-as-default-session-settings"]);
    r.finish("tui");
}

// ---------------------------------------------------------------------------
// telegram / discord (no network: only pairing, status, unbind and the
// "no token" failure of `run`)
// ---------------------------------------------------------------------------

#[test]
fn telegram() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["telegram"]);
    r.run(&["telegram", "status"]);
    r.run(&["telegram", "pair"]);
    r.run(&["telegram", "status"]);
    r.run(&["telegram", "unbind"]);
    r.run(&["telegram", "unbind", "--user-id", "42"]);
    r.run(&["telegram", "unbind", "--user-id", "abc"]);
    r.run(&["telegram", "run"]);
    r.finish("telegram");
}

#[test]
fn discord() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["discord"]);
    r.run(&["discord", "status"]);
    r.run(&["discord", "pair"]);
    r.run(&["discord", "pair", "--channel", "123456789012345678"]);
    r.run(&["discord", "status"]);
    r.run(&["discord", "unbind"]);
    r.run(&["discord", "unbind", "--user-id", "42"]);
    r.run(&["discord", "run"]);
    r.run(&["discord", "run", "--interval-secs", "1"]);
    r.finish("discord");
}

// ---------------------------------------------------------------------------
// sync (local FsDrive under <ca_home>/sync/remote; never a cloud provider)
// ---------------------------------------------------------------------------

#[test]
fn sync() {
    let sb = Sandbox::new();
    let mut r = Rec::new(&sb);
    r.help_tree(&["sync"]);
    r.run(&["sync", "preview"]);
    r.run(&["sync", "limits"]);
    r.run(&["sync", "devices"]);
    r.run(&["sync", "conflicts"]);
    r.run(&["sync", "tombstones"]);
    r.run(&["sync", "expired"]);
    r.run(&["sync", "history"]);
    r.run(&["sync", "diagnostics"]);
    r.run(&["sync", "purge-expired"]);
    r.run(&["sync", "purge-expired", "--confirm"]);
    r.run(&["sync", "register", "not-a-uuid"]);
    r.run(&["sync", "register", "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"]);
    r.run(&["sync", "register", "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"]);
    r.run(&["sync", "revoke", "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"]);
    r.run(&["sync", "trust", "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"]);
    r.run(&["sync", "revoke", MISSING]);
    r.run(&["sync", "devices"]);
    r.run(&["sync", "resolve", "no-such-slug", "local"]);
    r.run(&["sync", "resolve", "no-such-slug", "bogus"]);
    r.run(&["sync", "retry"]);
    r.run(&["sync", "cancel"]);
    // No key yet: transfers fail before touching anything remote.
    r.run(&["sync", "up"]);
    r.run(&["sync", "history"]);
    // Synthetic 32-byte key (not a secret), then a local round trip.
    let keys = sb.ca_home().join("keys");
    std::fs::create_dir_all(&keys).unwrap();
    std::fs::write(keys.join("cloud-sync.key"), [7u8; 32]).unwrap();
    r.quiet(&[
        "memory",
        "write",
        "--tier",
        "semantic",
        "--title",
        "Synced",
        "Synced body.",
    ]);
    r.run(&["sync", "preview"]);
    r.run(&["sync", "up"]);
    r.run(&["sync", "down"]);
    r.run(&["sync", "sync"]);
    r.run(&["sync", "conflicts"]);
    r.run(&["sync", "history"]);
    r.run(&["sync", "cancel"]);
    // A real conflict through the CLI: upload a journal, delete it locally, then
    // download. Base and remote still hold it, so the merge stages a
    // `delete-confirm` conflict under <ca_home>/sync/conflicts/.
    r.quiet(&["journal", "append", "--agent", "claude", "Synced note."]);
    r.run(&["sync", "up"]);
    let journal = sb.ca_home().join("journals/claude/journal.md");
    std::fs::remove_file(&journal).unwrap();
    r.run(&["sync", "down"]);
    r.run(&["sync", "conflicts"]);
    let slug = "journals__claude__journal.md";
    r.run(&["sync", "resolve", "../escape", "local"]);
    r.run(&["sync", "resolve", slug, "bogus"]);
    r.run(&["sync", "resolve", slug, "manual"]);
    r.note_exists(&journal);
    // `local` restores only from a local copy, and there is none (it was deleted).
    r.run(&["sync", "resolve", slug, "local"]);
    r.note_exists(&journal);
    // `keep-both` writes the remote side next to the live path as journal.remote.md.
    r.run(&["sync", "resolve", slug, "keep-both"]);
    r.note_exists(&journal);
    r.note_exists(&sb.ca_home().join("journals/claude/journal.remote.md"));
    // `remote` copies the remote side back to the live path.
    r.run(&["sync", "resolve", slug, "remote"]);
    r.note_exists(&journal);
    r.run(&["sync", "conflicts"]);
    r.run(&["audit", "list"]);
    r.finish("sync");
}

// ---------------------------------------------------------------------------
// tool (OS tool sandbox; harmless programs inside the sandbox only)
// ---------------------------------------------------------------------------

#[test]
fn tool() {
    let sb = Sandbox::new();
    let ws = sb.workspace("ws-tool");
    let ws_s = ws.to_str().unwrap();
    let mut r = Rec::new(&sb);
    r.help_tree(&["tool"]);
    r.run(&["tool", "pending"]);
    r.run(&["tool", "run"]);
    r.run(&[
        "tool", "run", "--cwd", ws_s, "echo", "hello", "-n", "--flag",
    ]);
    r.run(&["tool", "run", "--cwd", ws_s, "true"]);
    r.run(&["tool", "run", "--cwd", ws_s, "false"]);
    r.run(&["tool", "run", "--cwd", ws_s, "no-such-program-xyz"]);
    r.run(&["tool", "run", "--cwd", ws_s, "/bin/echo", "absolute"]);
    r.run(&["tool", "run", "--cwd", ws_s, "sh", "-c", "echo hi"]);
    r.run(&["tool", "run", "--cwd", "/nonexistent/dir", "echo", "x"]);
    r.run(&["tool", "run", "--cwd", ws_s, "--workspace", ws_s, "pwd"]);
    r.run(&["tool", "pending"]);
    r.run(&["tool", "approve", MISSING]);
    let pending = r.quiet(&["tool", "pending"]).json();
    if let Some(id) = pending.get(0).and_then(|p| p["id"].as_str()) {
        let id = id.to_string();
        r.run(&["tool", "approve", &id]);
        r.run(&["tool", "approve", &id]);
    }
    // Success path: `seq` is a real PATH program off the standard auto-allow
    // list, so it is proposed, then approved and run in the sandbox workspace.
    let proposed = r.run(&["tool", "run", "--cwd", ws_s, "seq", "3"]).json();
    let seq_id = proposed["audit_id"].as_str().unwrap().to_string();
    r.run(&["tool", "pending"]);
    r.run(&["tool", "approve", &seq_id]);
    r.run(&["tool", "approve", &seq_id]);
    r.run(&["tool", "pending"]);
    r.run(&["audit", "list"]);
    r.finish("tool");
}

// ---------------------------------------------------------------------------
// schedule
// ---------------------------------------------------------------------------

#[test]
fn schedule() {
    let sb = Sandbox::new();
    let ws = sb.workspace("ws-schedule");
    let ws = ws.to_str().unwrap();
    let mut r = Rec::new(&sb);
    r.help_tree(&["schedule"]);
    r.run(&["schedule", "list"]);
    r.run(&["schedule", "list", "--status", "bogus"]);
    r.run(&["schedule", "get", MISSING]);
    r.run(&["schedule", "cancel", MISSING]);
    r.run(&["schedule", "tick", "--now", "not-a-time"]);
    r.run(&["schedule", "tick", "--now", "2026-06-01T00:00:00Z"]);
    r.run(&["schedule", "create", "--name", "x"]);

    let base = |extra: &[&str]| -> Vec<String> {
        let mut v: Vec<String> = [
            "schedule",
            "create",
            "--name",
            "Nightly check",
            "--instruction",
            "Run the room checks.",
            "--target",
            "claude",
            "--workspace",
            ws,
            "--fire-at",
            "2026-01-01T00:00:00Z",
        ]
        .iter()
        .map(|s| s.to_string())
        .collect();
        v.extend(extra.iter().map(|s| s.to_string()));
        v
    };
    // Validation errors.
    let mut bad = base(&[]);
    bad[3] = " ".into();
    r.run(&bad);
    let mut bad = base(&[]);
    bad[5] = "".into();
    r.run(&bad);
    let mut bad = base(&[]);
    bad[7] = " ".into();
    r.run(&bad);
    let mut bad = base(&[]);
    bad[9] = "relative/ws".into();
    r.run(&bad);
    let mut bad = base(&[]);
    bad[11] = "tomorrow".into();
    r.run(&bad);
    r.run(&base(&["--deadline", "soon"]));
    r.run(&base(&["--repeat-interval-secs", "0"]));
    r.run(&base(&["--response-timeout-secs", "0"]));
    r.run(&base(&["--credit-allowance", "-1"]));
    r.run(&base(&["--max-attempts", "0"]));
    r.run(&base(&["--created-by", " "]));
    r.run(&base(&["--gate-criteria", "{}"]));
    r.run(&base(&["--gate-criteria", r#"[{"kind":"bogus"}]"#]));
    r.run(&base(&["--gate-combinator", "most"]));
    r.run(&base(&["--handoff-metadata", "[1]"]));
    r.run(&base(&["--context-filter", "bogus"]));

    r.quiet(&["agent", "register", "codex", "--name", "Codex"]);
    r.quiet(&["agent", "enroll", "--id", "claude"]);
    r.quiet(&["agent", "enroll", "--id", "codex"]);
    let one_shot = r.run(&base(&[])).id();
    let repeating = r
        .run(&[
            "schedule",
            "create",
            "--name",
            "Line cap",
            "--instruction",
            "Keep files short.",
            "--target",
            "team",
            "--workspace",
            ws,
            "--fire-at",
            "2026-01-01T00:00:00Z",
            "--repeat-interval-secs",
            "3600",
            "--response-timeout-secs",
            "600",
            "--gate-criteria",
            r#"[{"kind":"max_lines_per_file","max_lines":100,"globs":["**/*.rs"]}]"#,
            "--gate-combinator",
            "any",
            "--credit-allowance",
            "5",
            "--max-attempts",
            "3",
            "--deadline",
            "2026-12-31T00:00:00Z",
            "--created-by",
            "claude",
            "--handoff-metadata",
            r#"{"reason":"nightly","priority":2}"#,
            "--context-filter",
            "strip_tools,cap:5",
        ])
        .id();
    let mut quota_argv = base(&["--stop-on-quota-exhausted"]);
    quota_argv[11] = "2027-01-01T00:00:00Z".into();
    let quota = r.run(&quota_argv).id();
    let late = r
        .run(&[
            "schedule",
            "create",
            "--name",
            "Future",
            "--instruction",
            "Later.",
            "--target",
            "codex",
            "--workspace",
            ws,
            "--fire-at",
            "2030-01-01T00:00:00+02:00",
        ])
        .id();
    r.run(&["schedule", "list"]);
    r.run(&["schedule", "list", "--status", "scheduled"]);
    r.run(&["schedule", "get", &repeating]);
    r.run(&["schedule", "tick", "--now", "2026-06-01T00:00:00Z"]);
    r.run(&["schedule", "list", "--status", "active"]);
    r.run(&["msg", "list"]);
    r.run(&["wake", "list"]);
    r.run(&["schedule", "tick", "--now", "2026-06-01T00:30:00Z"]);
    // A reply correlated by task id completes the one-shot.
    r.run(&[
        "msg",
        "send",
        "--from",
        "claude",
        "--to",
        "human",
        "--task",
        &one_shot,
        "Checks done.",
    ]);
    r.run(&["schedule", "tick", "--now", "2026-06-01T02:00:00Z"]);
    r.run(&["schedule", "tick", "--now", "2026-06-01T04:00:00Z"]);
    r.run(&["schedule", "get", &one_shot]);
    r.run(&["schedule", "get", &repeating]);
    r.run(&["schedule", "cancel", &late]);
    r.run(&["schedule", "cancel", &late]);
    r.run(&["schedule", "get", &quota]);
    r.run(&["schedule", "tick", "--now", "2027-06-01T00:00:00Z"]);
    r.run(&["schedule", "list"]);
    r.run(&["audit", "list"]);
    r.finish("schedule");
}

// ---------------------------------------------------------------------------
// guardrail
// ---------------------------------------------------------------------------

#[test]
fn guardrail() {
    let sb = Sandbox::new();
    let ws = sb.workspace("ws-guardrail");
    let ws = ws.to_str().unwrap();
    let mut r = Rec::new(&sb);
    r.help_tree(&["guardrail"]);
    r.run(&["guardrail", "list"]);
    r.run(&["guardrail", "add", "--name", "x", "--stage", "input"]);
    r.run(&[
        "guardrail",
        "add",
        "--name",
        "x",
        "--stage",
        "middle",
        "--spec",
        r#"{"kind":"no_secrets"}"#,
    ]);
    r.run(&[
        "guardrail",
        "add",
        "--name",
        "x",
        "--stage",
        "input",
        "--mode",
        "eventually",
        "--spec",
        r#"{"kind":"no_secrets"}"#,
    ]);
    r.run(&[
        "guardrail",
        "add",
        "--name",
        "x",
        "--stage",
        "input",
        "--spec",
        "not json",
    ]);
    r.run(&[
        "guardrail",
        "add",
        "--name",
        "x",
        "--stage",
        "input",
        "--spec",
        r#"{"kind":"bogus"}"#,
    ]);
    let deny = r
        .run(&[
            "guardrail",
            "add",
            "--name",
            "No force push",
            "--stage",
            "input",
            "--spec",
            r#"{"kind":"deny_phrases","phrases":["force push","rm -rf"],"case_insensitive":true}"#,
        ])
        .id();
    r.run(&[
        "guardrail",
        "add",
        "--name",
        "Short replies",
        "--stage",
        "output",
        "--mode",
        "parallel",
        "--workspace",
        ws,
        "--spec",
        r#"{"kind":"max_chars","max":20}"#,
    ]);
    r.run(&[
        "guardrail",
        "add",
        "--name",
        "Must cite",
        "--stage",
        "output",
        "--spec",
        r#"{"kind":"require_phrases","phrases":["[Memory #"]}"#,
    ]);
    r.run(&[
        "guardrail",
        "add",
        "--name",
        "Secrets",
        "--stage",
        "input",
        "--spec",
        r#"{"kind":"no_secrets"}"#,
    ]);
    r.run(&["guardrail", "list"]);
    r.run(&["guardrail", "list", "--workspace", ws]);
    r.run(&["guardrail", "list", "--workspace", "/other/ws"]);
    r.run(&[
        "guardrail",
        "check",
        "--stage",
        "input",
        "Please review the room.",
    ]);
    r.run(&[
        "guardrail",
        "check",
        "--stage",
        "input",
        "Then FORCE PUSH to main.",
    ]);
    r.run(&[
        "guardrail",
        "check",
        "--stage",
        "input",
        "key sk-ant-api03-SYNTHETICSYNTHETICSYNTHETIC",
    ]);
    r.run(&["guardrail", "check", "--stage", "output", "Short."]);
    r.run(&[
        "guardrail",
        "check",
        "--stage",
        "output",
        "--workspace",
        ws,
        "This reply is far too long to pass.",
    ]);
    r.run(&[
        "guardrail",
        "check",
        "--stage",
        "output",
        "Cites [Memory #abc].",
    ]);
    r.run(&["guardrail", "check", "--stage", "sideways", "x"]);
    r.run_stdin(
        &["guardrail", "check", "--stage", "input", "-"],
        "stdin text with rm -rf inside\n",
    );
    r.run_stdin(
        &["guardrail", "check", "--stage", "input", "-"],
        "clean stdin text\n",
    );
    r.run(&["guardrail", "enable", &deny, "--on", "false"]);
    r.run(&[
        "guardrail",
        "check",
        "--stage",
        "input",
        "Then FORCE PUSH to main.",
    ]);
    r.run(&["guardrail", "enable", &deny]);
    r.run(&["guardrail", "enable", &deny, "--on", "maybe"]);
    r.run(&["guardrail", "enable", MISSING]);
    r.run(&["guardrail", "remove", &deny]);
    r.run(&["guardrail", "remove", &deny]);
    r.run(&["guardrail", "list"]);
    r.finish("guardrail");
}

// ---------------------------------------------------------------------------
// preflight (read-only inspector)
// ---------------------------------------------------------------------------

#[test]
fn preflight() {
    let sb = Sandbox::new();
    let ws = sb.workspace("ws-preflight");
    let ws_s = ws.to_str().unwrap();
    let mut r = Rec::new(&sb);
    r.help_tree(&["preflight"]);
    // Before init: the hub does not exist and must not be created.
    r.run(&["preflight"]);
    r.run(&["preflight", "--json"]);
    r.cases.push(json!({ "ca_home_entries_after_preflight": std::fs::read_dir(sb.ca_home()).unwrap().count() }));
    r.quiet(&["init"]);
    r.run(&["preflight"]);
    r.run(&["preflight", "--json"]);
    r.run(&["preflight", "--workspace", "relative/ws"]);
    r.run(&["preflight", "--workspace", ws_s]);
    let bus = ws.join(".agent").join("cache");
    std::fs::create_dir_all(&bus).unwrap();
    let bus_text = "coordination snapshot\n";
    std::fs::write(bus.join("AGENT_BUS.md"), bus_text).unwrap();
    r.keep_hex.push(sha256_hex(bus_text.as_bytes()));
    r.run(&["preflight", "--workspace", ws_s, "--json"]);
    r.run(&["preflight", "--session", MISSING]);
    r.run(&["preflight", "--session", MISSING, "--json"]);
    r.finish("preflight");
}

// ---------------------------------------------------------------------------
// Cross-command flow: what a Rogue Play team does through `ca` alone.
// ---------------------------------------------------------------------------

#[test]
fn flow() {
    let sb = Sandbox::new();
    let ws = sb.workspace("rogue-play");
    let ws = ws.to_str().unwrap();
    let mut r = Rec::new(&sb);
    r.run(&["init"]);
    r.run(&[
        "agent",
        "register",
        "claude",
        "--name",
        "Claude Cross",
        "--team",
        "cross",
    ]);
    r.run(&[
        "agent",
        "register",
        "codex",
        "--name",
        "Codex Cross",
        "--team",
        "cross",
    ]);
    r.run(&["agent", "register", "artist", "--name", "Rogue Artist"]);
    r.run(&["agent", "enroll", "--id", "cross/claude"]);
    r.run(&["agent", "enroll", "--id", "cross/codex"]);
    r.run(&["agent", "team"]);
    let note = r
        .run(&[
            "memory",
            "write",
            "--tier",
            "episodic",
            "--scope",
            "workspace",
            "--workspace",
            ws,
            "--agent",
            "cross/claude",
            "--title",
            "Card balance pass",
            "--tags",
            "cards,balance",
            "Fireball cost lowered from 3 to 2 after playtest.",
        ])
        .id();
    let rule = r
        .run(&[
            "memory",
            "write",
            "--tier",
            "semantic",
            "--agent",
            "cross/codex",
            "--title",
            "Cost rule",
            "--tags",
            "cards,rules",
            "No card may cost less than 1.",
        ])
        .id();
    r.run(&[
        "memory",
        "link",
        &note,
        &rule,
        "--relation",
        "constrained_by",
        "--created-by",
        "cross/codex",
    ]);
    r.run(&["memory", "search", "card"]);
    r.run(&["memory", "list", "--workspace", ws]);
    r.run(&["memory", "related", &rule]);
    let rule_short = r.alias_prefix(&rule, 8);
    let msg = r
        .run(&[
            "msg",
            "send",
            "--from",
            "cross/claude",
            "--to",
            "cross/codex",
            "--subject",
            "Balance",
            "--workspace",
            ws,
            &format!("Please check [Memory #{note}] against [Memory #{rule_short}]."),
        ])
        .id();
    r.run(&["msg", "memories", &msg]);
    r.run(&["msg", "poll", "--to", "cross/codex"]);
    r.run(&[
        "memory",
        "update",
        &note,
        "--body",
        "Fireball cost lowered from 3 to 2; within the cost rule.",
        "--tags",
        "cards,balance,checked",
    ]);
    r.run(&[
        "msg",
        "send",
        "--from",
        "cross/codex",
        "--to",
        "cross/claude",
        "Checked; fine.",
    ]);
    r.run(&["msg", "list"]);
    let sched = r
        .run(&[
            "schedule",
            "create",
            "--name",
            "Balance recheck",
            "--instruction",
            "Recheck card costs.",
            "--target",
            "cross/codex",
            "--workspace",
            ws,
            "--fire-at",
            "2026-03-01T09:00:00Z",
        ])
        .id();
    r.run(&["schedule", "tick", "--now", "2026-03-01T09:00:01Z"]);
    r.run(&["msg", "poll", "--to", "cross/codex"]);
    r.run(&["wake", "list", "--target", "cross/codex"]);
    r.run(&[
        "msg",
        "send",
        "--from",
        "cross/codex",
        "--to",
        "human",
        "--task",
        &sched,
        "Recheck done.",
    ]);
    r.run(&["schedule", "tick", "--now", "2026-03-01T10:00:00Z"]);
    r.run(&["schedule", "get", &sched]);
    r.run(&[
        "journal",
        "append",
        "--agent",
        "cross/claude",
        "--shared",
        "--topic",
        "balance",
        "Pass complete.",
    ]);
    r.run(&["journal", "list", "--topic", "balance"]);
    r.run(&["memory", "promote", &note, "--to", "semantic"]);
    r.run(&["memory", "list", "--tier", "semantic"]);
    r.run(&["audit", "verify"]);
    r.finish("flow");
}
