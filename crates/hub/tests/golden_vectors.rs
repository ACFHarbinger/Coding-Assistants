//! Golden recorder, lane P1 unit `vectors` (docs/planning/dashboard-migration.md §7).
//! Writes only fixtures/golden/vectors/.
//!
//! An integration test, so the real fastembed MiniLM embedder runs (the crate's own
//! `cfg(test)` build swaps in a hashing stub). The model is read from the existing
//! fastembed cache (`$HOME/.coding-assistants/models/fastembed`, or
//! `CA_GOLDEN_FASTEMBED_CACHE`) through fastembed's `HF_HOME` override: nothing is copied
//! and nothing is downloaded (`HF_HUB_OFFLINE=1`, `HF_ENDPOINT` points at a closed local
//! port, and hf-hub returns cached files before it would ever touch the network).
//!
//! Fixtures:
//! * `vectors.json`: model id, dimension, and 24 texts with their vectors (7 decimals)
//!   and L2 norms, read back from `memory_vectors` exactly as the hub stored them.
//! * `storage.json`: the vec0 table layout, element type and byte order, one row as hex.
//! * `search.json`: plain, semantic and hybrid (RRF) results over 30 seeded memories.
//!
//! Run: `HF_HUB_OFFLINE=1 cargo test -p hub --features golden --test golden_vectors`
//! (add `CA_GOLDEN_RECORD=1` to write the fixtures).

use hub::golden::{check_or_record, Normalizer};
use hub::{HubStore, MemoryRecord, MemoryScope, MemoryTier};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock};

const AREA: &str = "vectors";
const FASTEMBED_REPO: &str = "Qdrant/all-MiniLM-L6-v2-onnx";
const RRF_K: f32 = 60.0;

/// One store at a time: the embedder is a process-wide `Mutex`, and serializing keeps
/// the CPU use of three parallel ONNX sessions off a shared machine.
static SERIAL: Mutex<()> = Mutex::new(());

fn model_cache() -> PathBuf {
    if let Ok(dir) = std::env::var("CA_GOLDEN_FASTEMBED_CACHE") {
        if !dir.trim().is_empty() {
            return PathBuf::from(dir.trim());
        }
    }
    let home = std::env::var("HOME").expect("HOME must be set to find the fastembed cache");
    Path::new(&home)
        .join(".coding-assistants")
        .join("models")
        .join("fastembed")
}

/// Point fastembed at the cached model and make sure nothing can be downloaded.
fn offline_embedder_env() -> &'static PathBuf {
    static CACHE: OnceLock<PathBuf> = OnceLock::new();
    CACHE.get_or_init(|| {
        let cache = model_cache();
        let snapshot_dir = cache.join("models--Qdrant--all-MiniLM-L6-v2-onnx");
        assert!(
            snapshot_dir.is_dir(),
            "cached fastembed model not found under {}; this recorder never downloads it",
            cache.display()
        );
        std::env::set_var("HF_HOME", &cache);
        std::env::set_var("HF_HUB_OFFLINE", "1");
        // Any cache miss must fail fast instead of reaching huggingface.co.
        std::env::set_var("HF_ENDPOINT", "http://127.0.0.1:9");
        // Skip the settings lookup and the OpenAI override.
        std::env::set_var("CA_MEMORY_EMBEDDING_PROVIDER", "local");
        std::env::remove_var("OPENAI_API_KEY");
        cache
    })
}

fn open_store(dir: &Path) -> HubStore {
    offline_embedder_env();
    HubStore::open(dir).expect("open hub store")
}

/// A second connection to the same `hub.db`. `HubStore::open` registered sqlite-vec as
/// an auto-extension for this process, so vec0 tables are readable here too.
fn raw_conn(dir: &Path) -> rusqlite::Connection {
    rusqlite::Connection::open(dir.join("hub.db")).expect("open hub.db")
}

fn blob_to_f32_le(blob: &[u8]) -> Vec<f32> {
    assert_eq!(
        blob.len() % 4,
        0,
        "vector blob length must be a multiple of 4"
    );
    blob.chunks_exact(4)
        .map(|c| f32::from_le_bytes([c[0], c[1], c[2], c[3]]))
        .collect()
}

fn round_to(value: f64, decimals: i32) -> f64 {
    let scale = 10f64.powi(decimals);
    let rounded = (value * scale).round() / scale;
    if rounded == 0.0 {
        0.0 // no "-0.0" in fixtures
    } else {
        rounded
    }
}

fn l2_norm(v: &[f32]) -> f64 {
    v.iter()
        .map(|x| f64::from(*x) * f64::from(*x))
        .sum::<f64>()
        .sqrt()
}

fn stored_vectors(conn: &rusqlite::Connection) -> HashMap<String, Vec<f32>> {
    let mut stmt = conn
        .prepare("SELECT memory_id, embedding FROM memory_vectors")
        .expect("prepare vector read");
    let rows = stmt
        .query_map([], |r| {
            Ok((r.get::<_, String>(0)?, r.get::<_, Vec<u8>>(1)?))
        })
        .expect("read vectors");
    rows.map(|row| {
        let (id, blob) = row.expect("vector row");
        (id, blob_to_f32_le(&blob))
    })
    .collect()
}

fn meta_value(conn: &rusqlite::Connection, key: &str) -> Option<String> {
    conn.query_row("SELECT value FROM meta WHERE key = ?1", [key], |r| r.get(0))
        .ok()
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

fn long_text_under_limit() -> String {
    // About 200 word-piece tokens: below MiniLM's 256-token truncation.
    "Agents share a memory store. Each memory has a tier, a scope and tags. \
     Short-term notes are compacted into episodic memories after a while, and \
     the most useful episodic memories are promoted to semantic knowledge. \
     Search combines a lexical leg that matches substrings in titles, bodies and \
     tags with a semantic leg that ranks stored embeddings by cosine distance. \
     The two rankings are fused with reciprocal rank fusion so that a record \
     found by both legs rises to the top. Workspace recall only returns global \
     memories and memories of the caller's own workspace, never another \
     workspace's notes. When the embedding model changes, every stored vector is \
     dropped and rebuilt, because distances from two models cannot be compared."
        .to_string()
}

fn long_text_over_limit() -> String {
    // Well over 256 tokens, so MiniLM truncates it; numbered so the cut point matters.
    (1..=60)
        .map(|i| format!("Sentence number {i} describes step {i} of the long migration plan."))
        .collect::<Vec<_>>()
        .join(" ")
}

fn embedding_texts() -> Vec<(&'static str, &'static str, String)> {
    vec![
        ("t01", "single word", "hello".into()),
        ("t02", "single letter", "a".into()),
        ("t03", "greeting with punctuation", "Hello, world!".into()),
        (
            "t04",
            "pangram",
            "The quick brown fox jumps over the lazy dog.".into(),
        ),
        (
            "t05",
            "domain sentence",
            "SQLite stores memory vectors in a vec0 virtual table.".into(),
        ),
        ("t06", "uppercase", "UPPERCASE SHOUTING TEXT".into()),
        (
            "t07",
            "rust code",
            "fn main() { println!(\"{}\", 1 + 2); }".into(),
        ),
        (
            "t08",
            "python code with newline and indent",
            "def add(a, b):\n    return a + b\n".into(),
        ),
        (
            "t09",
            "sql",
            "SELECT id, title FROM memories WHERE stale = 0 ORDER BY created_at DESC;".into(),
        ),
        ("t10", "punctuation only", "?!...;;--".into()),
        ("t11", "ellipsis only", "...".into()),
        ("t12", "numbers", "1234567890 3.14159 -42".into()),
        ("t13", "url", "https://example.com/path?query=1&b=2".into()),
        (
            "t14",
            "tabs and newlines",
            "tab\tseparated\tvalues\nand newlines\r\nmixed".into(),
        ),
        (
            "t15",
            "leading and trailing whitespace (embedded untrimmed)",
            "   leading and trailing whitespace   ".into(),
        ),
        (
            "t16",
            "latin accents",
            "Café naïve résumé, déjà vu at the façade".into(),
        ),
        ("t17", "japanese", "日本語のテキストを埋め込む".into()),
        ("t18", "cyrillic", "Привет, мир! Как дела?".into()),
        ("t19", "arabic", "مرحبا بالعالم".into()),
        ("t20", "emoji", "deploy finished 🚀🔥✨ all green ✅".into()),
        (
            "t21",
            "mixed scripts",
            "Mixed English, 中文, Ελληνικά and हिन्दी in one line".into(),
        ),
        (
            "t22",
            "medium paragraph",
            "The nightly job failed because the integration test timed out while \
             waiting for the local server to bind its port. Retrying with a longer \
             timeout fixed it, but the root cause is a slow disk on the build machine."
                .into(),
        ),
        (
            "t23",
            "long text under the 256-token limit",
            long_text_under_limit(),
        ),
        (
            "t24",
            "long text over the 256-token limit (truncated)",
            long_text_over_limit(),
        ),
    ]
}

#[test]
fn golden_vectors_embeddings() {
    let _serial = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let dir = tempfile::tempdir().unwrap();
    let store = open_store(dir.path());
    let texts = embedding_texts();
    assert_eq!(texts.len(), 24);
    for (key, _, text) in &texts {
        // `title = None`, no tags: the embedded text is exactly `text`.
        store
            .upsert_memory_vector(key, None, text, &[])
            .unwrap_or_else(|e| panic!("embedding {key} failed: {e}"));
    }
    let conn = raw_conn(dir.path());
    let vectors = stored_vectors(&conn);
    let model_marker = meta_value(&conn, "embedding_model");
    let snapshot = std::fs::read_to_string(
        offline_embedder_env()
            .join("models--Qdrant--all-MiniLM-L6-v2-onnx")
            .join("refs")
            .join("main"),
    )
    .map(|s| s.trim().to_string())
    .ok();

    let mut dimension = None;
    let entries: Vec<Value> = texts
        .iter()
        .map(|(key, kind, text)| {
            let v = vectors
                .get(*key)
                .unwrap_or_else(|| panic!("no stored vector for {key}"));
            match dimension {
                None => dimension = Some(v.len()),
                Some(d) => assert_eq!(d, v.len()),
            }
            json!({
                "key": key,
                "kind": kind,
                "text": text,
                "chars": text.chars().count(),
                "l2_norm": round_to(l2_norm(v), 7),
                "vector": v.iter().map(|x| round_to(f64::from(*x), 7)).collect::<Vec<_>>(),
            })
        })
        .collect();

    let value = json!({
        "model": {
            "hub_model_id": model_marker,
            "fastembed_model": "AllMiniLML6V2",
            "hf_repo": FASTEMBED_REPO,
            "hf_snapshot": snapshot,
            "files": ["model.onnx", "tokenizer.json", "config.json",
                      "special_tokens_map.json", "tokenizer_config.json"],
        },
        "dimension": dimension,
        "pipeline": {
            "tokenizer": "tokenizer.json; padding BatchLongest with [PAD]=0; truncation right at \
                          min(512, tokenizer_config.model_max_length=256) = 256 tokens incl. [CLS]/[SEP]",
            "inputs": ["input_ids", "attention_mask", "token_type_ids (all 0)"],
            "output": "last_hidden_state",
            "pooling": "mean over tokens weighted by attention_mask",
            "normalization": "v / (||v||_2 + 1e-12)",
            "prefix": "none (no query:/passage: prefix)",
            "batch": "one text per call (hub embeds texts singly)",
            "memory_text": "title + ' ' + body + ' ' + tags joined by ' ' (title/tags omitted when absent); body untrimmed",
            "query_text": "query.trim()",
        },
        "rounding": "each element rounded to 7 decimals from the stored float32; l2_norm computed in f64 over the float32 values",
        "texts": entries,
    });
    check_or_record(AREA, "vectors.json", &Normalizer::new().normalize(value));
}

#[test]
fn golden_vectors_storage() {
    let _serial = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let dir = tempfile::tempdir().unwrap();
    let store = open_store(dir.path());
    let text = "The quick brown fox jumps over the lazy dog.";
    store
        .upsert_memory_vector("row-a", None, text, &[])
        .unwrap();
    store
        .upsert_memory_vector(
            "row-b",
            None,
            "SQLite stores memory vectors in a vec0 virtual table.",
            &[],
        )
        .unwrap();
    // Upsert replaces: the hub deletes then re-inserts, so the row id moves on.
    store
        .upsert_memory_vector("row-a", None, text, &[])
        .unwrap();
    drop(store);

    let conn = raw_conn(dir.path());
    let mut stmt = conn
        .prepare(
            "SELECT type, name, sql FROM sqlite_master \
             WHERE name LIKE 'memory_vectors%' ORDER BY name",
        )
        .unwrap();
    let schema: Vec<Value> = stmt
        .query_map([], |r| {
            Ok(json!({
                "type": r.get::<_, String>(0)?,
                "name": r.get::<_, String>(1)?,
                "sql": r.get::<_, Option<String>>(2)?,
            }))
        })
        .unwrap()
        .collect::<Result<_, _>>()
        .unwrap();

    let rows: Vec<(i64, String, Vec<u8>)> = conn
        .prepare("SELECT rowid, memory_id, embedding FROM memory_vectors ORDER BY rowid")
        .unwrap()
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .unwrap()
        .collect::<Result<_, _>>()
        .unwrap();
    let (rowid, memory_id, blob) = rows
        .iter()
        .find(|(_, id, _)| id == "row-a")
        .cloned()
        .expect("row-a stored");
    let floats = blob_to_f32_le(&blob);
    let reencoded: Vec<u8> = floats.iter().flat_map(|f| f.to_le_bytes()).collect();
    assert_eq!(
        reencoded, blob,
        "stored blob is plain little-endian float32"
    );
    let row_b = &rows.iter().find(|(_, id, _)| id == "row-b").unwrap().2;

    let vec_version: String = conn
        .query_row("SELECT vec_version()", [], |r| r.get(0))
        .unwrap();
    let via_json: String = conn
        .query_row("SELECT vec_to_json(?1)", [&blob], |r| r.get(0))
        .unwrap();
    let parsed: Vec<f64> = serde_json::from_str(&via_json).unwrap();
    assert_eq!(parsed.len(), floats.len());
    let distance: f64 = conn
        .query_row(
            "SELECT vec_distance_cosine(?1, ?2)",
            rusqlite::params![blob, row_b],
            |r| r.get(0),
        )
        .unwrap();
    let dot: f64 = floats
        .iter()
        .zip(blob_to_f32_le(row_b))
        .map(|(a, b)| f64::from(*a) * f64::from(b))
        .sum();
    let marker = meta_value(&conn, "embedding_model");

    let value = json!({
        "table": "memory_vectors",
        "kind": "sqlite-vec vec0 virtual table (not a plain BLOB column)",
        "sqlite_vec_version": vec_version,
        "schema": schema,
        "columns": {
            "embedding": "float[384], distance_metric=cosine",
            "memory_id": "auxiliary column (+memory_id TEXT): stored, not indexed, no foreign key",
        },
        "element_type": "float32",
        "endianness": "little",
        "bytes_per_vector": blob.len(),
        "meta_embedding_model": marker,
        "write_path": "DELETE FROM memory_vectors WHERE memory_id = ?1; \
                       INSERT INTO memory_vectors (embedding, memory_id) VALUES (?1 /* f32 LE blob */, ?2)",
        "query_path": "WHERE embedding MATCH ?blob AND k = (SELECT COUNT(*) FROM memory_vectors) ORDER BY distance; \
                       similarity = clamp(1 - distance, -1, 1); rows with similarity <= 0.05 dropped",
        "row_count_after_upserts": rows.len(),
        "row_ids_in_order": rows.iter().map(|(rowid, id, _)| json!([rowid, id])).collect::<Vec<_>>(),
        "example_row": {
            "rowid": rowid,
            "memory_id": memory_id,
            "text": text,
            "embedding_hex": hex(&blob),
            "first_4_floats": floats.iter().take(4).map(|x| f64::from(*x)).collect::<Vec<_>>(),
        },
        "example_distance": {
            "between": ["row-a", "row-b"],
            "vec_distance_cosine": round_to(distance, 6),
            "one_minus_dot": round_to(1.0 - dot, 6),
        },
    });
    check_or_record(AREA, "storage.json", &Normalizer::new().normalize(value));
}

const WS_ALPHA: &str = "/work/alpha";
const WS_BETA: &str = "/work/beta";

struct Seed {
    key: &'static str,
    tier: MemoryTier,
    scope: MemoryScope,
    workspace: Option<&'static str>,
    agent: Option<&'static str>,
    title: Option<&'static str>,
    body: &'static str,
    tags: &'static [&'static str],
}

fn seeds() -> Vec<Seed> {
    use MemoryScope::{Global as G, Workspace as W};
    use MemoryTier::{Episodic as E, Semantic as S, ShortTerm as T};
    let a = Some(WS_ALPHA);
    let b = Some(WS_BETA);
    let s = |key, tier, scope, workspace, agent, title, body, tags| Seed {
        key,
        tier,
        scope,
        workspace,
        agent,
        title,
        body,
        tags,
    };
    vec![
        s("m01", S, G, None, Some("claude"), Some("SQLite vector index"),
          "Memory vectors live in a sqlite-vec vec0 table with cosine distance.", &["sqlite", "vectors"]),
        s("m02", S, W, a, Some("codex"), Some("Hybrid search"),
          "Hybrid search fuses the lexical and semantic rankings with reciprocal rank fusion.", &["search"]),
        s("m03", E, W, a, Some("grok"), Some("Flaky integration test"),
          "The server test timed out waiting for the port to bind; a longer timeout fixed it.", &["tests", "ci"]),
        s("m04", E, G, None, Some("gemini"), Some("Deploy checklist"),
          "Before a deploy, run the migrations, back up hub.db and tag the release.", &["deploy", "release"]),
        s("m05", T, W, b, Some("claude"), None,
          "Rolled back the deploy after the health check failed on the canary host.", &["deploy"]),
        s("m06", S, G, None, None, Some("Rust error handling"),
          "Library code returns thiserror enums; binaries wrap them with context.", &["rust"]),
        s("m07", E, W, a, Some("kimi"), Some("Glass theme"),
          "Redesigned the navigation tabs with translucent glassmorphism backgrounds.", &["ui", "css"]),
        s("m08", S, G, None, Some("codex"), Some("Embedding model"),
          "Local embeddings use MiniLM-L6-v2 through fastembed: 384 dimensions, mean pooling, L2 normalized.", &["embeddings", "vectors"]),
        s("m09", T, W, b, None, None,
          "Remember to buy coffee beans and oat milk for the office.", &[]),
        s("m10", E, G, None, Some("qwen"), Some("Café menu"),
          "The café near the office serves a great flat white and croissants.", &["food"]),
        s("m11", S, W, a, Some("claude"), Some("SQLite WAL mode"),
          "The hub opens hub.db in WAL journal mode with a five second busy timeout.", &["sqlite"]),
        s("m12", E, W, b, Some("grok"), Some("Port 5555 listener"),
          "The TCP listener on port 5555 speaks JSON lines to the Android client.", &["network", "android"]),
        s("m13", S, G, None, Some("gemini"), Some("Audit hash chain"),
          "Each audit event stores the previous hash so deleting a row breaks the chain.", &["audit", "security"]),
        s("m14", T, G, None, None, Some("Weekend plan"),
          "Hiking in the mountains on Saturday if the weather holds.", &["personal"]),
        s("m15", E, W, a, Some("codex"), Some("Vector search regression"),
          "Semantic search returned nothing until the vec0 table was rebuilt after a model change.", &["vectors", "search", "bug"]),
        s("m16", S, G, None, Some("kimi"), Some("Python port plan"),
          "The dashboard migration ports the hub store to Python and the UI to C++ Qt.", &["migration"]),
        s("m17", E, G, None, Some("claude"), Some("Unicode titles"),
          "Titles like 日本語 and Привет must survive the round trip through SQLite unchanged.", &["unicode"]),
        s("m18", T, W, a, Some("grok"), None,
          "TODO: fix the flaky test in the scheduler before the next release.", &["tests"]),
        s("m19", S, W, b, Some("qwen"), Some("Keyring entries"),
          "Credentials are stored in the OS keyring under the coding-assistants service.", &["secrets"]),
        s("m20", E, G, None, Some("gemini"), Some("Release notes"),
          "Version 0.9 shipped hybrid memory search and workspace-scoped recall.", &["release", "search"]),
        s("m21", S, G, None, Some("codex"), Some("Reciprocal rank fusion"),
          "RRF scores each list position as 1/(60 + rank) and sums the scores across lists.", &["search", "ranking"]),
        s("m22", E, W, a, Some("kimi"), Some("Deploy script"),
          "The deploy script copies the bundle, restarts the service and tails the logs.", &["deploy", "ops"]),
        s("m23", T, G, None, None, None,
          "Garden: water the tomatoes and basil every morning during the heat wave.", &[]),
        s("m24", S, W, b, Some("claude"), Some("Settings file"),
          "settings.toml keeps every key on save; comments may be lost by other writers.", &["settings"]),
        s("m25", E, G, None, Some("grok"), Some("Café wifi"),
          "Worked from the café; the wifi dropped every ten minutes so pushes failed.", &["network"]),
        s("m26", S, G, None, Some("qwen"), Some("Test isolation"),
          "Tests that change CA_HOME take a shared lock so parallel runs do not race.", &["tests", "rust"]),
        s("m27", E, W, a, Some("gemini"), Some("Vector dimensions"),
          "OpenAI embeddings are requested at 384 dimensions to match the local model.", &["vectors", "embeddings"]),
        s("m28", T, W, b, Some("codex"), None,
          "Slow disk on the build machine makes the release build take twenty minutes.", &["ci"]),
        s("m29", S, G, None, Some("kimi"), Some("Memory tiers"),
          "Short-term notes compact into episodic memories; useful ones are promoted to semantic.", &["memory"]),
        s("m30", E, G, None, Some("claude"), Some("Emoji in bodies"),
          "Status updates like 🚀 shipped and ✅ green are stored as plain UTF-8 text.", &["unicode"]),
    ]
}

fn round6(x: f32) -> f64 {
    round_to(f64::from(x), 6)
}

fn rrf(rank: usize) -> f32 {
    1.0 / (RRF_K + rank as f32 + 1.0)
}

/// The fused list the hub builds, recomputed from its two public legs with the same
/// f32 arithmetic. Ties are put in seed-key order here; the hub leaves them in
/// `HashMap` order (unspecified).
fn expected_fusion(
    lexical: &[String],
    semantic: &[String],
) -> Vec<(String, f32, Option<usize>, Option<usize>)> {
    let mut scores: Vec<(String, f32, Option<usize>, Option<usize>)> = Vec::new();
    for (rank, key) in lexical.iter().enumerate() {
        scores.push((key.clone(), rrf(rank), Some(rank + 1), None));
    }
    for (rank, key) in semantic.iter().enumerate() {
        if let Some(entry) = scores.iter_mut().find(|e| &e.0 == key) {
            entry.1 += rrf(rank);
            entry.3 = Some(rank + 1);
        } else {
            scores.push((key.clone(), rrf(rank), None, Some(rank + 1)));
        }
    }
    scores.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap().then_with(|| a.0.cmp(&b.0)));
    scores
}

struct Ids(HashMap<String, String>);

impl Ids {
    fn key(&self, record: &MemoryRecord) -> String {
        self.0
            .get(&record.id)
            .unwrap_or_else(|| panic!("unknown memory id {}", record.id))
            .clone()
    }
}

/// Hybrid results, canonicalized: ordered by score (desc) then seed key. When the last
/// returned score is shared with candidates that did not make the cut, which of them
/// the hub returns is unspecified, so those slots are reported as `<tie>`.
fn hybrid_case(
    store: &HubStore,
    ids: &Ids,
    query: &str,
    limit: usize,
    scope: Option<MemoryScope>,
    workspace: Option<&str>,
) -> Value {
    let got = store
        .search_memories_hybrid(query, limit, scope, None, workspace)
        .unwrap();
    // The legs exactly as the hub computes them (see search_memories_hybrid_impl).
    let semantic: Vec<String> = store
        .search_memories_semantic(query, limit * 2, scope, None, workspace)
        .unwrap()
        .iter()
        .map(|(r, _)| ids.key(r))
        .collect();
    let lexical: Vec<String> = store
        .search_memories(query.trim())
        .unwrap()
        .into_iter()
        .filter(|m| scope.is_none_or(|s| m.scope == s.as_str()))
        .filter(|m| workspace.is_none_or(|w| m.workspace_path.as_deref() == Some(w)))
        .take(limit * 2)
        .map(|r| ids.key(&r))
        .collect();
    let fused = expected_fusion(&lexical, &semantic);

    let mut got_keyed: Vec<(String, f32)> = got.iter().map(|(r, s)| (ids.key(r), *s)).collect();
    // The hub's output must be one valid top-`limit` of the fused list.
    assert_eq!(got_keyed.len(), fused.len().min(limit.max(1)), "{query}");
    for (key, score) in &got_keyed {
        let expected = fused
            .iter()
            .find(|e| &e.0 == key)
            .unwrap_or_else(|| panic!("{query}: {key} not in fused list"));
        assert_eq!(expected.1, *score, "{query}: score of {key}");
    }
    let cut = got_keyed
        .iter()
        .map(|(_, s)| *s)
        .fold(f32::INFINITY, f32::min);
    for e in fused.iter().filter(|e| e.1 > cut) {
        assert!(
            got_keyed.iter().any(|(k, _)| k == &e.0),
            "{query}: {} scores above the cut but is missing",
            e.0
        );
    }
    got_keyed.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap().then_with(|| a.0.cmp(&b.0)));
    let tied_at_cut: Vec<String> = fused
        .iter()
        .filter(|e| e.1 == cut)
        .map(|e| e.0.clone())
        .collect();
    let chosen_at_cut = got_keyed.iter().filter(|(_, s)| *s == cut).count();
    let boundary_tie = tied_at_cut.len() > chosen_at_cut;
    let results: Vec<Value> = got_keyed
        .iter()
        .map(|(key, score)| {
            let id = if boundary_tie && *score == cut {
                "<tie>".to_string()
            } else {
                key.clone()
            };
            json!({ "id": id, "score": round6(*score) })
        })
        .collect();

    json!({
        "call": "search_memories_hybrid",
        "query": query,
        "limit": limit,
        "scope": scope.map(|s| s.as_str()),
        "workspace_path": workspace,
        "legs": {
            "lexical_top_2x_limit": lexical,
            "semantic_top_2x_limit": semantic,
        },
        "fused": fused.iter().map(|(key, score, lex, sem)| json!({
            "id": key,
            "score": round6(*score),
            "lexical_rank": lex,
            "semantic_rank": sem,
        })).collect::<Vec<_>>(),
        "results": results,
        "boundary_tie": if boundary_tie {
            json!({ "score": round6(cut), "candidates": tied_at_cut, "slots": chosen_at_cut })
        } else {
            Value::Null
        },
    })
}

fn semantic_case(
    store: &HubStore,
    ids: &Ids,
    query: &str,
    limit: usize,
    tier: Option<MemoryTier>,
) -> Value {
    let hits = store
        .search_memories_semantic(query, limit, None, tier, None)
        .unwrap();
    json!({
        "call": "search_memories_semantic",
        "query": query,
        "limit": limit,
        "tier": tier.map(|t| t.as_str()),
        "results": hits.iter().map(|(r, sim)| json!({
            "id": ids.key(r),
            "similarity": round6(*sim),
        })).collect::<Vec<_>>(),
    })
}

#[test]
fn golden_vectors_search() {
    let _serial = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let dir = tempfile::tempdir().unwrap();
    let store = open_store(dir.path());

    let mut ids = HashMap::new();
    let mut seed_rows = Vec::new();
    for seed in seeds() {
        let tags: Vec<String> = seed.tags.iter().map(|t| t.to_string()).collect();
        let record = store
            .write_memory(
                seed.tier,
                seed.scope,
                seed.agent,
                seed.workspace,
                seed.title,
                seed.body,
                &tags,
            )
            .unwrap();
        ids.insert(record.id.clone(), seed.key.to_string());
        seed_rows.push(json!({
            "id": seed.key,
            "tier": seed.tier.as_str(),
            "scope": seed.scope.as_str(),
            "workspace_path": seed.workspace,
            "agent_id": seed.agent,
            "title": seed.title,
            "body": seed.body,
            "tags": seed.tags,
        }));
    }
    let ids = Ids(ids);
    {
        let conn = raw_conn(dir.path());
        let n: i64 = conn
            .query_row("SELECT COUNT(*) FROM memory_vectors", [], |r| r.get(0))
            .unwrap();
        assert_eq!(n, 30, "every seeded memory has a vector");
    }

    let queries = [
        "sqlite",
        "vector search",
        "deploy",
        "café",
        "how do I fix a flaky test?",
    ];
    let mut cases = Vec::new();
    for query in queries {
        let plain: Vec<String> = store
            .search_memories(query)
            .unwrap()
            .iter()
            .map(|r| ids.key(r))
            .collect();
        cases.push(json!({
            "query": query,
            "plain": {
                "call": "search_memories",
                "order": "created_at DESC (seed order reversed), LIMIT 100",
                "results": plain,
            },
            "semantic": semantic_case(&store, &ids, query, 10, None),
            "hybrid": hybrid_case(&store, &ids, query, 5, None, None),
        }));
    }
    let filtered = vec![
        hybrid_case(
            &store,
            &ids,
            "vector search",
            5,
            Some(MemoryScope::Workspace),
            Some(WS_ALPHA),
        ),
        semantic_case(&store, &ids, "deploy", 10, Some(MemoryTier::Semantic)),
    ];

    let value = json!({
        "seeds": {
            "insert_order": "m01..m30 in this order, one write_memory call each (created_at increases)",
            "embedded_text": "title + ' ' + body + ' ' + tags.join(' ')",
            "memories": seed_rows,
        },
        "rules": {
            "plain": "stale = 0 AND (body LIKE %q% OR IFNULL(title,'') LIKE %q% OR tags_json LIKE %q%), \
                      q = query.trim(); ORDER BY created_at DESC LIMIT 100 (LIKE is ASCII case-insensitive)",
            "semantic": "query.trim() embedded; vec0 exact KNN over all rows; filters applied after KNN; \
                         similarity = clamp(1 - cosine distance); keep similarity > 0.05; LIMIT max(limit,1)",
            "hybrid": "lexical = plain results filtered, first 2*limit; semantic = semantic(limit*2); \
                       score = sum over legs of 1/(60 + rank0 + 1) in f32; sort desc; truncate to max(limit,1). \
                       Equal scores keep HashMap order in Rust (unspecified); here ties are listed by id.",
            "rounding": "scores and similarities rounded to 6 decimals",
            "ids": "memory UUIDs replaced by seed keys m01..m30",
        },
        "cases": cases,
        "filtered_cases": filtered,
    });
    check_or_record(AREA, "search.json", &Normalizer::new().normalize(value));
}
