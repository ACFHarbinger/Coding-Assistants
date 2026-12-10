//! Golden fixtures for the Python/C++ port (docs/planning/dashboard-migration.md, lane P1).
//!
//! A recorder calls [`check_or_record`] with a JSON value. With `CA_GOLDEN_RECORD=1`
//! the value is written under `fixtures/golden/<area>/<name>`; otherwise the stored file
//! must match, so every recorder is also a regression test that the Rust code still
//! produces what the fixtures say. Values pass through a [`Normalizer`] first, so ids,
//! clock readings and machine paths do not make two runs differ.
//!
//! Compiled for this crate's tests and, through the `golden` feature, for the tests of
//! `src-tauri` and `crates/cli`. Never part of a release build.

use serde_json::Value;
use std::collections::HashMap;
use std::path::{Path, PathBuf};

/// Environment variable that switches recorders from checking to writing.
pub const RECORD_ENV: &str = "CA_GOLDEN_RECORD";

/// Repository root (two levels above this crate's manifest).
pub fn repo_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .ancestors()
        .nth(2)
        .expect("crates/hub sits two levels below the repo root")
        .to_path_buf()
}

/// `fixtures/golden/<area>/<name>` under the repository root.
pub fn fixture_path(area: &str, name: &str) -> PathBuf {
    assert!(
        is_plain_segment(area) && is_plain_segment(name),
        "fixture area and name must be plain file names: {area}/{name}"
    );
    repo_root()
        .join("fixtures")
        .join("golden")
        .join(area)
        .join(name)
}

fn is_plain_segment(s: &str) -> bool {
    !s.is_empty() && s != "." && s != ".." && !s.contains('/') && !s.contains('\\')
}

/// True when the recorder should write fixtures instead of checking them.
pub fn recording() -> bool {
    std::env::var(RECORD_ENV).map(|v| v == "1").unwrap_or(false)
}

/// Pretty JSON with sorted object keys and a trailing newline.
pub fn to_fixture_text(value: &Value) -> String {
    // serde_json's default `Map` is a BTreeMap, so keys come out sorted.
    let mut text = serde_json::to_string_pretty(value).expect("JSON values always serialize");
    text.push('\n');
    text
}

/// Write the fixture when recording; otherwise assert the stored fixture is identical.
pub fn check_or_record(area: &str, name: &str, value: &Value) {
    let path = fixture_path(area, name);
    let text = to_fixture_text(value);
    if recording() {
        std::fs::create_dir_all(path.parent().unwrap()).expect("create fixture dir");
        std::fs::write(&path, text).expect("write fixture");
        return;
    }
    let stored = std::fs::read_to_string(&path).unwrap_or_else(|_| {
        panic!(
            "missing golden fixture {}; record it with {RECORD_ENV}=1",
            path.display()
        )
    });
    if stored != text {
        let at = stored
            .lines()
            .zip(text.lines())
            .position(|(a, b)| a != b)
            .map(|i| i + 1)
            .unwrap_or_else(|| stored.lines().count().min(text.lines().count()) + 1);
        panic!(
            "golden fixture {} differs from the Rust output at line {at}; \
             re-record with {RECORD_ENV}=1 only if the change is intended",
            path.display()
        );
    }
}

/// Write raw bytes when recording (e.g. a Rust-written `hub.db`). Such files cannot be
/// compared byte for byte, so outside recording mode only their presence is checked.
pub fn record_bytes(area: &str, name: &str, bytes: &[u8]) {
    let path = fixture_path(area, name);
    if recording() {
        std::fs::create_dir_all(path.parent().unwrap()).expect("create fixture dir");
        std::fs::write(&path, bytes).expect("write fixture");
    } else {
        assert!(
            path.is_file(),
            "missing golden fixture {}; record it with {RECORD_ENV}=1",
            path.display()
        );
    }
}

/// Replaces run-specific strings with stable placeholders.
///
/// * UUIDs (anywhere in a string) become `<uuid:N>`, numbered in first-seen order, so
///   two references to the same id stay equal.
/// * Whole-string RFC 3339 timestamps become `<ts:N>`, numbered the same way.
/// * Registered path prefixes (temp dirs, `$HOME`) become their label.
///
/// Numbers (counts, sizes) are left alone; callers zero out other volatile fields
/// themselves before normalizing.
#[derive(Default)]
pub struct Normalizer {
    uuids: HashMap<String, String>,
    timestamps: HashMap<String, String>,
    paths: Vec<(String, String)>,
}

impl Normalizer {
    pub fn new() -> Self {
        let mut n = Self::default();
        if let Ok(home) = std::env::var("HOME") {
            if !home.is_empty() {
                n.add_path(home, "<home>");
            }
        }
        n
    }

    /// Replace `prefix` with `label` in every string. Longer prefixes win.
    pub fn add_path(&mut self, prefix: impl Into<String>, label: &str) {
        self.paths.push((prefix.into(), label.to_string()));
        self.paths.sort_by(|a, b| b.0.len().cmp(&a.0.len()));
    }

    pub fn normalize(&mut self, value: Value) -> Value {
        match value {
            Value::String(s) => Value::String(self.normalize_str(&s)),
            Value::Array(items) => {
                Value::Array(items.into_iter().map(|v| self.normalize(v)).collect())
            }
            Value::Object(map) => Value::Object(
                map.into_iter()
                    .map(|(k, v)| {
                        let k = self.normalize_str(&k);
                        (k, self.normalize(v))
                    })
                    .collect(),
            ),
            other => other,
        }
    }

    pub fn normalize_str(&mut self, s: &str) -> String {
        if chrono::DateTime::parse_from_rfc3339(s).is_ok() {
            let next = self.timestamps.len() + 1;
            return self
                .timestamps
                .entry(s.to_string())
                .or_insert_with(|| format!("<ts:{next}>"))
                .clone();
        }
        let mut out = s.to_string();
        for (prefix, label) in &self.paths {
            if !prefix.is_empty() {
                out = out.replace(prefix.as_str(), label);
            }
        }
        self.replace_uuids(&out)
    }

    fn replace_uuids(&mut self, s: &str) -> String {
        let bytes = s.as_bytes();
        let mut out = String::with_capacity(s.len());
        let mut i = 0;
        while i < bytes.len() {
            if i + 36 <= bytes.len() && is_uuid(&bytes[i..i + 36]) {
                let id = s[i..i + 36].to_ascii_lowercase();
                let next = self.uuids.len() + 1;
                let label = self
                    .uuids
                    .entry(id)
                    .or_insert_with(|| format!("<uuid:{next}>"))
                    .clone();
                out.push_str(&label);
                i += 36;
            } else {
                let ch = s[i..].chars().next().unwrap();
                out.push(ch);
                i += ch.len_utf8();
            }
        }
        out
    }
}

fn is_uuid(b: &[u8]) -> bool {
    b.iter().enumerate().all(|(i, c)| match i {
        8 | 13 | 18 | 23 => *c == b'-',
        _ => c.is_ascii_hexdigit(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn ids_and_times_get_stable_placeholders() {
        let mut n = Normalizer::default();
        let a = "123e4567-e89b-42d3-a456-426614174000";
        let b = "7acdda1c-9a68-4d08-8ca0-6f2bce8327b7";
        let v = n.normalize(json!({
            "id": a,
            "ref": format!("task {a} after {b}"),
            "at": "2026-12-10T21:00:00Z",
            "again": "2026-12-10T21:00:00Z",
            "later": "2026-12-10T22:00:00+00:00",
            "n": 3
        }));
        assert_eq!(
            v,
            json!({
                "id": "<uuid:1>",
                "ref": "task <uuid:1> after <uuid:2>",
                "at": "<ts:1>",
                "again": "<ts:1>",
                "later": "<ts:2>",
                "n": 3
            })
        );
    }

    #[test]
    fn longer_path_prefixes_win() {
        let mut n = Normalizer::default();
        n.add_path("/tmp/x", "<tmp>");
        n.add_path("/tmp/x/hub", "<hub>");
        assert_eq!(n.normalize_str("/tmp/x/hub/hub.db"), "<hub>/hub.db");
        assert_eq!(n.normalize_str("/tmp/x/other"), "<tmp>/other");
    }

    #[test]
    fn fixture_names_cannot_escape() {
        let bad = std::panic::catch_unwind(|| fixture_path("..", "x.json"));
        assert!(bad.is_err());
        assert!(
            fixture_path("schema", "tables.json").ends_with("fixtures/golden/schema/tables.json")
        );
    }

    #[test]
    fn fixture_text_is_sorted_and_ends_with_newline() {
        let text = to_fixture_text(&json!({"b": 1, "a": 2}));
        assert!(text.find("\"a\"").unwrap() < text.find("\"b\"").unwrap());
        assert!(text.ends_with('\n'));
    }
}
