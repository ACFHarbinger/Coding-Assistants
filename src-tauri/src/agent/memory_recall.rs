use super::memory_format::{fit_to_budget, format_prompt, RecallHit};
use hub::HubStore;
use serde::Serialize;

const CHAR_BUDGET: usize = 6_000;

/// Structured, prompt-visible recall data for the desktop's future memory UI.
#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct MemoryRecallEvent {
    pub role: String,
    pub workspace: String,
    pub limit: u8,
    pub memories: Vec<RecalledMemory>,
}

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RecalledMemory {
    pub id: String,
    pub title: Option<String>,
    pub body: String,
    pub scope: String,
    pub tier: String,
    pub score: f32,
}

pub async fn append_recalled_memories(
    prompt: &mut String,
    task: &str,
    workspace: &str,
) -> Option<(u8, Vec<RecalledMemory>)> {
    let workspace = workspace.to_string();
    let task = task.to_string();
    let outcome = tokio::task::spawn_blocking(move || {
        let settings = hub::SettingsStore::open(hub::default_hub_home());
        let policy = settings.effective(Some(&workspace)).orchestration;
        if !policy.memory_recall_enabled {
            return Ok::<Option<(u8, Vec<(hub::MemoryRecord, f32)>)>, String>(None);
        }
        let store = HubStore::open(hub::default_hub_home()).map_err(|error| error.to_string())?;
        let hits = store
            .search_memories_for_workspace_recall(
                &task,
                usize::from(policy.memory_recall_limit),
                &workspace,
            )
            .map_err(|error| error.to_string())?;
        Ok(Some((policy.memory_recall_limit, hits)))
    })
    .await;
    let Ok(Ok(Some((limit, hits)))) = outcome else {
        if let Ok(Err(error)) = outcome {
            eprintln!("Memory recall skipped: {error}");
        }
        return None;
    };
    let recalled = fit_to_budget(
        hits.into_iter()
            .map(|(record, score)| RecallHit {
                id: record.id,
                title: record.title,
                body: record.body,
                scope: record.scope,
                tier: record.tier,
                score,
            })
            .collect(),
        CHAR_BUDGET,
    );
    if recalled.is_empty() {
        return None;
    }
    prompt.push_str("Recalled Shared Memory (workspace and global; relevance-ranked):\n");
    prompt.push_str(&format_prompt(&recalled));
    prompt.push_str("\n\n");
    Some((
        limit,
        recalled
            .into_iter()
            .map(|hit| RecalledMemory {
                id: hit.id,
                title: hit.title,
                body: hit.body,
                scope: hit.scope,
                tier: hit.tier,
                score: hit.score,
            })
            .collect(),
    ))
}
