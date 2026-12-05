//! IPC-facing orchestration types.
//!
//! Split from `orchestrator.rs` so the task loop stays within the 500-line
//! source cap. Field names and serde defaults are unchanged.

use crate::client::llm::ModelConfig;
use serde::{Deserialize, Serialize};

#[derive(Clone, Serialize, Deserialize)]
pub struct AgentEvent {
    pub source: String,     // Planner, Developer, Reviewer
    pub event_type: String, // "thought" (input) or "response" (output)
    pub content: String,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct RoleConfig {
    pub name: String,
    pub config: ModelConfig,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct AgentConfig {
    pub roles: Vec<RoleConfig>,
    pub work_dir: String,
    pub mcp_config: String,
    #[serde(default)]
    pub auto_consolidate_memories: bool,
    #[serde(default = "default_consolidation_threshold")]
    pub auto_consolidation_min_clusters: usize,
    #[serde(default = "default_consolidation_cooldown_minutes")]
    pub auto_consolidation_cooldown_minutes: u64,
}

fn default_consolidation_threshold() -> usize {
    2
}

fn default_consolidation_cooldown_minutes() -> u64 {
    60
}
