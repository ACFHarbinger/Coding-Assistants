//! Shared Hub read model for the Ratatui TUI client (T2 / #136, T5 / #139).
//!
//! One read-only snapshot of hub data (work sessions, team roster, channel
//! messages, tasks, audit streams, effective settings, agent budgets, provider
//! profiles and backup names), loaded from CA control over HTTP.

use crate::control::{
    AgentMetrics, AgentRecord, AuditEvent, BudgetStatus, Control, ControlError, EffectiveSettings,
    LoadStatus, MessageRecord, PendingGateApproval, ProfileSnapshot, TaskRecord, WakeRecord,
    WorkSessionRecord,
};
use std::path::Path;

/// How `settings.toml` was read. Control never sends the file's path.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SettingsLoad {
    pub status: LoadStatus,
}

#[derive(Debug, Clone)]
pub struct HubReadModel {
    pub work_sessions: Vec<WorkSessionRecord>,
    pub team_members: Vec<AgentRecord>,
    pub all_agents: Vec<AgentRecord>,
    pub channel_messages: Vec<MessageRecord>,
    pub inbox_messages: Vec<MessageRecord>,
    pub tasks: Vec<TaskRecord>,
    pub pending_gates: Vec<PendingGateApproval>,
    pub pending_wakes: Vec<WakeRecord>,
    pub audit_events: Vec<AuditEvent>,
    pub all_audit_events: Vec<AuditEvent>,
    pub effective_settings: EffectiveSettings,
    pub agent_budgets: Vec<BudgetStatus>,
    pub agent_metrics: Vec<AgentMetrics>,
    pub settings_load: SettingsLoad,
    pub profiles: Vec<ProfileSnapshot>,
    /// Settings backup file names, newest first.
    pub backups: Vec<String>,
}

impl HubReadModel {
    pub fn empty(effective_settings: EffectiveSettings) -> Self {
        Self {
            work_sessions: vec![],
            team_members: vec![],
            all_agents: vec![],
            channel_messages: vec![],
            inbox_messages: vec![],
            tasks: vec![],
            pending_gates: vec![],
            pending_wakes: vec![],
            audit_events: vec![],
            all_audit_events: vec![],
            effective_settings,
            agent_budgets: vec![],
            agent_metrics: vec![],
            settings_load: SettingsLoad {
                status: LoadStatus::Loaded,
            },
            profiles: vec![],
            backups: vec![],
        }
    }

    /// Load every view's data. The calls that were required in the hub-linked
    /// TUI (`?`) still fail the load; the ones it tolerated (`unwrap_or_default`)
    /// still fall back to empty, which also covers routes control lacks.
    pub fn load(
        control: &dyn Control,
        workspace: Option<&Path>,
        active_session: Option<&str>,
    ) -> Result<Self, ControlError> {
        let ws_str = workspace.map(|p| p.display().to_string());
        let effective_settings = control.effective_settings(ws_str.as_deref())?;

        let work_sessions = control.list_work_sessions()?;
        let all_agents = control.list_agents()?;
        let team_members = all_agents
            .iter()
            .filter(|agent| agent.team_member)
            .cloned()
            .collect();

        let channel_id = active_session
            .map(|s| format!("session:{s}"))
            .unwrap_or_else(|| "general".to_string());

        let channel_messages = control.list_channel_messages(&channel_id, 50)?;
        let inbox_messages = control
            .list_messages(Some("human"), None)
            .unwrap_or_default();

        let tasks = control.list_tasks()?;
        let pending_gates = control
            .list_pending_gate_approvals(Some("pending"))
            .unwrap_or_default();
        let pending_wakes = control.list_wakes(None, true).unwrap_or_default();
        let audit_events = control.list_settings_audit_events()?;
        let all_audit_events = control.list_audit_events(false).unwrap_or_default();

        let agent_budgets = control.list_agent_budgets().unwrap_or_default();
        let agent_metrics = control.list_agent_metrics().unwrap_or_default();
        let settings_load = SettingsLoad {
            status: control.settings_load_status()?,
        };
        let profiles = control.list_profiles().unwrap_or_default();
        let backups = control.list_settings_backups().unwrap_or_default();

        Ok(Self {
            work_sessions,
            team_members,
            all_agents,
            channel_messages,
            inbox_messages,
            tasks,
            pending_gates,
            pending_wakes,
            audit_events,
            all_audit_events,
            effective_settings,
            agent_budgets,
            agent_metrics,
            settings_load,
            profiles,
            backups,
        })
    }
}
