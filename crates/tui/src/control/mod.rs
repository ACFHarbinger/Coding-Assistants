//! The TUI's view of CA control (plan Q4): every hub and settings call the TUI
//! used to make in-process now goes over HTTP to control.
//!
//! [`Control`] is the one interface the app talks to; [`HttpControl`] serves it
//! from control's routes. Calls that control has no route for yet go to the
//! path the TUI proposes for them (see `pending.rs`); until a lane adds that
//! route, they fail with [`ControlError::NotAvailable`].

pub mod http;
mod pending;
mod routes;
pub mod wire;

pub use http::{ControlClient, ControlConfig, DEFAULT_CONTROL_URL};
pub use pending::PROPOSED_ROUTES;
pub use routes::HttpControl;
pub use wire::*;

use serde_json::Value;
use std::fmt;

/// Why a control call failed.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ControlError {
    /// No connection, a timeout, or a bad control URL.
    Unreachable(String),
    /// Control answered with an error status and message.
    Refused { status: u16, message: String },
    /// This control has no route for the call (`name` is the hub function).
    NotAvailable(&'static str),
    /// The answer was not the JSON the TUI expects.
    BadResponse(String),
}

impl fmt::Display for ControlError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Unreachable(detail) => write!(f, "CA control is unreachable ({detail})"),
            Self::Refused { message, .. } => write!(f, "{message}"),
            Self::NotAvailable(name) => write!(f, "not available from control yet: {name}"),
            Self::BadResponse(detail) => write!(f, "unexpected answer from CA control: {detail}"),
        }
    }
}

impl std::error::Error for ControlError {}

pub type ControlResult<T> = Result<T, ControlError>;

/// A task- or wake-tagged send (`POST /ca/messages/tagged`).
#[derive(Debug, Clone, Default)]
pub struct TaggedSend<'a> {
    pub from: &'a str,
    pub to: &'a [String],
    pub is_task: bool,
    pub is_wake: bool,
    pub body: &'a str,
    pub subject: Option<&'a str>,
    pub workspace: Option<&'a str>,
    pub task: Option<&'a str>,
    pub session_id: Option<&'a str>,
}

/// Everything the TUI reads from or writes to the hub and `settings.toml`.
pub trait Control {
    // Hub reads.
    fn data_dir(&self) -> ControlResult<String>;
    fn list_work_sessions(&self) -> ControlResult<Vec<WorkSessionRecord>>;
    fn list_agents(&self) -> ControlResult<Vec<AgentRecord>>;
    fn list_team_members(&self) -> ControlResult<Vec<AgentRecord>>;
    fn list_channel_messages(
        &self,
        channel: &str,
        limit: usize,
    ) -> ControlResult<Vec<MessageRecord>>;
    fn list_messages(
        &self,
        to: Option<&str>,
        status: Option<&str>,
    ) -> ControlResult<Vec<MessageRecord>>;
    fn list_tasks(&self) -> ControlResult<Vec<TaskRecord>>;
    fn list_pending_gate_approvals(
        &self,
        status: Option<&str>,
    ) -> ControlResult<Vec<PendingGateApproval>>;
    fn list_wakes(
        &self,
        target: Option<&str>,
        pending_only: bool,
    ) -> ControlResult<Vec<WakeRecord>>;
    fn list_settings_audit_events(&self) -> ControlResult<Vec<AuditEvent>>;
    fn list_audit_events(&self, pending_only: bool) -> ControlResult<Vec<AuditEvent>>;
    fn list_agent_metrics(&self) -> ControlResult<Vec<AgentMetrics>>;
    fn list_memories(
        &self,
        scope: Option<&str>,
        tier: Option<&str>,
        workspace: Option<&str>,
        include_stale: bool,
    ) -> ControlResult<Vec<MemoryRecord>>;
    fn search_memories(&self, query: &str) -> ControlResult<Vec<MemoryRecord>>;

    // Hub writes.
    fn resolve_gate_approval(&self, id: &str, approve: bool) -> ControlResult<PendingGateApproval>;
    fn set_message_status(&self, id: &str, status: &str) -> ControlResult<MessageRecord>;
    fn mark_read(&self, agent: &str, scope: &str) -> ControlResult<()>;
    fn send_tagged_message(&self, send: &TaggedSend<'_>) -> ControlResult<Vec<SendOutcome>>;
    #[allow(clippy::too_many_arguments)]
    fn send_session_message(
        &self,
        from: &str,
        session_id: &str,
        to: &[String],
        body: &str,
        subject: Option<&str>,
        workspace: Option<&str>,
        task: Option<&str>,
    ) -> ControlResult<Vec<MessageRecord>>;
    #[allow(clippy::too_many_arguments)]
    fn send_message(
        &self,
        from: &str,
        to: &str,
        kind: &str,
        body: &str,
        subject: Option<&str>,
        workspace: Option<&str>,
        task: Option<&str>,
    ) -> ControlResult<MessageRecord>;
    fn create_work_session(
        &self,
        name: &str,
        member_ids: Option<&[String]>,
        workspace_id: Option<&str>,
    ) -> ControlResult<WorkSessionRecord>;
    fn purge_workspace_transcript(&self, workspace: &str) -> ControlResult<usize>;
    fn purge_workspace_memories(&self, workspace: &str) -> ControlResult<usize>;
    fn purge_workspace_data(&self, workspace: &str) -> ControlResult<WorkspacePurgeReport>;

    // Settings reads.
    fn effective_settings(&self, workspace: Option<&str>) -> ControlResult<EffectiveSettings>;
    fn settings_load_status(&self) -> ControlResult<LoadStatus>;
    fn list_profiles(&self) -> ControlResult<Vec<ProfileSnapshot>>;
    fn list_agent_budgets(&self) -> ControlResult<Vec<BudgetStatus>>;

    // Settings writes.
    fn update_backup_retention(
        &self,
        workspace: Option<&str>,
        retention: u32,
    ) -> ControlResult<EffectiveSettings>;
    fn set_default_workspace(&self, workspace: Option<&str>) -> ControlResult<EffectiveSettings>;
    fn set_default_session(
        &self,
        workspace: Option<&str>,
        session: Option<&str>,
    ) -> ControlResult<EffectiveSettings>;
    fn set_workspace_default_profile(
        &self,
        workspace: &str,
        harness: &str,
        profile: &str,
    ) -> ControlResult<EffectiveSettings>;
    fn remove_profile(&self, name: &str) -> ControlResult<Vec<ProfileSnapshot>>;

    // No route yet: proposed paths in `pending.rs`.
    fn list_settings_backups(&self) -> ControlResult<Vec<String>>;
    fn update_tui_settings(&self, patch: &TuiPatch) -> ControlResult<EffectiveSettings>;
    fn reset_workspace_overrides(&self, workspace: &str) -> ControlResult<EffectiveSettings>;
    fn restore_settings_backup(&self, name: &str) -> ControlResult<String>;
    fn quarantine_settings(&self) -> ControlResult<String>;
}
