//! JSON shapes CA control answers with. They follow the hub's serde shapes
//! (`crates/hub/src/store/types.rs`, `store/models/mod.rs`, `settings/model.rs`),
//! which the Python routes keep byte for byte. Only what the TUI reads is typed;
//! unknown fields are ignored so a newer control still decodes.

use serde::{Deserialize, Serialize};
use std::collections::HashMap;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AgentRecord {
    pub id: String,
    pub display_name: String,
    pub created_at: String,
    #[serde(default)]
    pub card_json: Option<String>,
    #[serde(default)]
    pub team_member: bool,
    #[serde(default)]
    pub avatar_attachment_id: Option<String>,
    #[serde(default)]
    pub role: Option<String>,
    #[serde(default)]
    pub oversight_role: Option<String>,
    #[serde(default)]
    pub effective_oversight_role: Option<String>,
    #[serde(default)]
    pub custom_display_name: bool,
    #[serde(default)]
    pub animated_avatar: bool,
    #[serde(default)]
    pub vtuber_character: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WorkSessionRecord {
    pub id: String,
    pub name: String,
    pub created_at: String,
    pub member_ids: Vec<String>,
    #[serde(default)]
    pub workspace_id: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MessageRecord {
    pub id: String,
    pub from_agent: String,
    pub to_agent: String,
    pub workspace_path: Option<String>,
    pub task_id: Option<String>,
    pub kind: String,
    pub status: String,
    pub subject: Option<String>,
    pub body: String,
    pub created_at: String,
    pub acked_at: Option<String>,
}

/// Message status tokens (`hub::MessageStatus::as_str`).
pub mod message_status {
    pub const PENDING: &str = "pending";
    pub const ACKED: &str = "acked";
    pub const DONE: &str = "done";
    pub const CANCELLED: &str = "cancelled";
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MemoryRecord {
    pub id: String,
    pub scope: String,
    pub workspace_path: Option<String>,
    pub tier: String,
    pub agent_id: Option<String>,
    pub title: Option<String>,
    pub body: String,
    pub tags_json: String,
    pub created_at: String,
    pub updated_at: String,
    pub stale: bool,
    pub source_event_id: Option<String>,
    pub tool: Option<String>,
}

/// Per-recipient record of a send (C11).
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SendOutcome {
    pub id: String,
    pub subject: String,
    pub from_agent: String,
    pub to_agent: String,
    pub is_task: bool,
    pub is_wake: bool,
    pub accepted: bool,
    pub enrolled: bool,
    pub wake_requested: bool,
    pub reason: Option<String>,
    pub policy_decision: String,
    pub message_id: Option<String>,
    pub created_at: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PendingGateApproval {
    pub id: String,
    pub subject: String,
    pub from_agent: String,
    pub to_agents: Vec<String>,
    pub is_task: bool,
    pub is_wake: bool,
    pub body: String,
    pub workspace_path: Option<String>,
    pub task_id: Option<String>,
    pub session_id: Option<String>,
    pub reason: String,
    pub status: String,
    pub created_at: String,
    pub resolved_at: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WakeRecord {
    pub id: String,
    pub target_agent: String,
    pub message_id: Option<String>,
    pub reason: Option<String>,
    pub status: String,
    pub requires_human_gate: bool,
    pub created_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WorkflowStep {
    pub agent: String,
    #[serde(default)]
    pub role: Option<String>,
    pub instruction: String,
    #[serde(default)]
    pub max_retries: u32,
    #[serde(default)]
    pub parallel_group: Option<String>,
    #[serde(default)]
    pub peer: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TaskRecord {
    pub id: String,
    pub title: String,
    pub workspace_path: Option<String>,
    pub status: String,
    pub step_index: i64,
    pub steps: Vec<WorkflowStep>,
    pub created_at: String,
    pub updated_at: String,
    pub last_message_id: Option<String>,
    #[serde(default)]
    pub output_watermark_id: Option<String>,
    pub attempts: HashMap<String, u32>,
    pub open_agents: Vec<String>,
    pub pending_agents: Vec<String>,
    pub max_parallel: u32,
    pub require_human_approval: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AuditEvent {
    pub id: String,
    pub root_path: String,
    pub path: String,
    pub operation: String,
    pub observed_at: String,
    pub process_json: String,
    pub content_hash: Option<String>,
    pub previous_hash: Option<String>,
    pub event_hash: String,
    pub status: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BudgetStatus {
    pub agent_id: String,
    pub limit_units: f64,
    pub spent_units: f64,
    pub paused: bool,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AgentMetrics {
    pub agent_id: String,
    pub lines_written: i64,
    pub tokens_used: i64,
    pub tokens_cached: i64,
    pub provider_calls: i64,
    pub output_chars: i64,
    pub updated_at: String,
}

/// Rows deleted by `POST /ca/settings/danger/purge-workspace`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkspacePurgeReport {
    pub messages: usize,
    pub memories: usize,
}

// ---------------------------------------------------------------------------- settings

/// Whether an effective field came from the global default or a workspace override.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "snake_case")]
pub enum FieldStatus {
    #[default]
    Inherited,
    Override,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct TuiSettings {
    pub prefix_chord: String,
    pub unicode_fallback: bool,
    pub bell_notification: bool,
    pub high_contrast: bool,
}

impl Default for TuiSettings {
    fn default() -> Self {
        Self {
            prefix_chord: "ctrl+b".to_string(),
            unicode_fallback: false,
            bell_notification: true,
            high_contrast: true,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProfileSnapshot {
    pub name: String,
    pub provider: String,
    pub model: Option<String>,
    pub base_url: Option<String>,
    pub secret_source: String,
    pub secret_badge: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct EffectiveHarnessSettings {
    pub harness: String,
    #[serde(default)]
    pub default_profile: Option<String>,
    #[serde(default)]
    pub default_profile_status: FieldStatus,
    #[serde(default)]
    pub selected_model: Option<String>,
    #[serde(default)]
    pub selected_model_status: FieldStatus,
    #[serde(default)]
    pub selected_effort: Option<String>,
    #[serde(default)]
    pub selected_effort_status: FieldStatus,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct EffectiveOrchestrationPolicy {
    pub confirm_new_enrollment: bool,
    pub confirm_new_enrollment_status: FieldStatus,
    pub confirm_broadcast: bool,
    pub confirm_broadcast_status: FieldStatus,
    pub auto_enrollment_allowed: bool,
    pub auto_enrollment_allowed_status: FieldStatus,
    pub sandbox_strictness: String,
    pub sandbox_strictness_status: FieldStatus,
    pub retention_days: Option<u32>,
    pub retention_days_status: FieldStatus,
    pub export_enabled: bool,
    pub export_enabled_status: FieldStatus,
    pub link_suggestion_mode: String,
    pub link_suggestion_mode_status: FieldStatus,
    pub memory_recall_enabled: bool,
    pub memory_recall_enabled_status: FieldStatus,
    pub memory_recall_limit: u32,
    pub memory_recall_limit_status: FieldStatus,
}

impl Default for EffectiveOrchestrationPolicy {
    fn default() -> Self {
        let inherited = FieldStatus::Inherited;
        Self {
            confirm_new_enrollment: true,
            confirm_new_enrollment_status: inherited,
            confirm_broadcast: true,
            confirm_broadcast_status: inherited,
            auto_enrollment_allowed: true,
            auto_enrollment_allowed_status: inherited,
            sandbox_strictness: "standard".to_string(),
            sandbox_strictness_status: inherited,
            retention_days: None,
            retention_days_status: inherited,
            export_enabled: true,
            export_enabled_status: inherited,
            link_suggestion_mode: "off".to_string(),
            link_suggestion_mode_status: inherited,
            memory_recall_enabled: true,
            memory_recall_enabled_status: inherited,
            memory_recall_limit: 5,
            memory_recall_limit_status: inherited,
        }
    }
}

/// `GET /ca/settings/effective`: global defaults merged with one workspace.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct EffectiveSettings {
    pub schema_version: u32,
    pub workspace: Option<String>,
    pub backup_retention: u32,
    pub backup_retention_status: FieldStatus,
    pub default_workspace: Option<String>,
    pub default_workspace_status: FieldStatus,
    pub default_session: Option<String>,
    pub default_session_status: FieldStatus,
    #[serde(default)]
    pub profiles: Vec<ProfileSnapshot>,
    #[serde(default)]
    pub harnesses: Vec<EffectiveHarnessSettings>,
    pub orchestration: EffectiveOrchestrationPolicy,
    pub tui: TuiSettings,
}

impl Default for EffectiveSettings {
    /// What control answers with no `settings.toml` (the `missingFile` golden case),
    /// Used while control cannot be reached.
    fn default() -> Self {
        Self {
            schema_version: 1,
            workspace: None,
            backup_retention: 3,
            backup_retention_status: FieldStatus::Inherited,
            default_workspace: None,
            default_workspace_status: FieldStatus::Inherited,
            default_session: None,
            default_session_status: FieldStatus::Inherited,
            profiles: vec![],
            harnesses: vec![],
            orchestration: EffectiveOrchestrationPolicy::default(),
            tui: TuiSettings::default(),
        }
    }
}

/// `GET /ca/settings/load-status`: how `settings.toml` was read (no path).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub enum LoadStatus {
    Missing,
    Loaded,
    Invalid { reason: String },
    Unreadable { reason: String },
}

/// A partial update of the `[tui]` table (proposed route, see `control::pending`).
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct TuiPatch {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub prefix_chord: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub unicode_fallback: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub bell_notification: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub high_contrast: Option<bool>,
}
