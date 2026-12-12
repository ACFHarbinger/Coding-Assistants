//! [`HttpControl`]: the [`Control`] trait served from CA control's HTTP routes.

use super::http::encode_path_segment;
use super::*;
use serde_json::json;

/// [`Control`] over CA control's HTTP routes.
#[derive(Debug, Clone)]
pub struct HttpControl {
    client: ControlClient,
}

impl HttpControl {
    pub fn new(config: ControlConfig) -> Self {
        Self {
            client: ControlClient::new(config),
        }
    }

    /// `CA_CONTROL_URL` and `CA_CONTROL_TOKEN`.
    pub fn from_env() -> Self {
        Self::new(ControlConfig::from_env())
    }

    pub fn url(&self) -> &str {
        self.client.url()
    }
}

fn some(value: Option<&str>) -> Option<String> {
    value.map(str::to_string)
}

fn flag(value: bool) -> Option<String> {
    Some(if value { "true" } else { "false" }.to_string())
}

impl Control for HttpControl {
    fn data_dir(&self) -> ControlResult<String> {
        self.client
            .get("hub_get_data_dir", "/ca/agents/data-dir", &[])
    }

    fn list_work_sessions(&self) -> ControlResult<Vec<WorkSessionRecord>> {
        self.client
            .get("hub_list_work_sessions", "/ca/sessions", &[])
    }

    fn list_agents(&self) -> ControlResult<Vec<AgentRecord>> {
        self.client.get("hub_list_agents", "/ca/agents", &[])
    }

    fn list_team_members(&self) -> ControlResult<Vec<AgentRecord>> {
        self.client.get("hub_list_team_members", "/ca/team", &[])
    }

    fn list_channel_messages(
        &self,
        channel: &str,
        limit: usize,
    ) -> ControlResult<Vec<MessageRecord>> {
        let query = [
            ("channel", Some(channel.to_string())),
            ("limit", Some(limit.to_string())),
        ];
        self.client
            .get("hub_list_channel_messages", "/ca/channels/messages", &query)
    }

    fn list_messages(
        &self,
        to: Option<&str>,
        status: Option<&str>,
    ) -> ControlResult<Vec<MessageRecord>> {
        let query = [("to", some(to)), ("status", some(status))];
        self.client.get("hub_list_messages", "/ca/messages", &query)
    }

    fn list_tasks(&self) -> ControlResult<Vec<TaskRecord>> {
        self.client.get("hub_list_tasks", "/ca/tasks", &[])
    }

    fn list_pending_gate_approvals(
        &self,
        status: Option<&str>,
    ) -> ControlResult<Vec<PendingGateApproval>> {
        let query = [("status", some(status))];
        self.client.get(
            "hub_list_pending_gate_approvals",
            "/ca/roles/gate-approvals",
            &query,
        )
    }

    fn list_wakes(
        &self,
        target: Option<&str>,
        pending_only: bool,
    ) -> ControlResult<Vec<WakeRecord>> {
        let query = [
            ("target", some(target)),
            ("pending_only", flag(pending_only)),
        ];
        self.client.get("hub_list_wakes", "/ca/wakes", &query)
    }

    fn list_settings_audit_events(&self) -> ControlResult<Vec<AuditEvent>> {
        self.client.get(
            "settings_list_audit_events",
            "/ca/settings/audit-events",
            &[],
        )
    }

    fn list_audit_events(&self, pending_only: bool) -> ControlResult<Vec<AuditEvent>> {
        let query = [("pending_only", flag(pending_only))];
        self.client
            .get("hub_list_audit_events", "/ca/audit", &query)
    }

    fn list_agent_metrics(&self) -> ControlResult<Vec<AgentMetrics>> {
        self.client
            .get("hub_list_agent_metrics", "/ca/metrics", &[])
    }

    fn list_memories(
        &self,
        scope: Option<&str>,
        tier: Option<&str>,
        workspace: Option<&str>,
        include_stale: bool,
    ) -> ControlResult<Vec<MemoryRecord>> {
        let query = [
            ("scope", some(scope)),
            ("tier", some(tier)),
            ("workspace", some(workspace)),
            ("include_stale", flag(include_stale)),
        ];
        self.client.get("hub_list_memories", "/ca/memory", &query)
    }

    fn search_memories(&self, query: &str) -> ControlResult<Vec<MemoryRecord>> {
        let query = [("query", Some(query.to_string()))];
        self.client
            .get("hub_search_memories", "/ca/memory/search", &query)
    }

    fn resolve_gate_approval(&self, id: &str, approve: bool) -> ControlResult<PendingGateApproval> {
        let body = json!({"id": id, "approve": approve});
        self.client.send(
            "hub_resolve_gate_approval",
            "POST",
            "/ca/roles/gate-approvals/resolve",
            &[],
            Some(&body),
        )
    }

    fn set_message_status(&self, id: &str, status: &str) -> ControlResult<MessageRecord> {
        let path = format!("/ca/messages/{}/status", encode_path_segment(id));
        self.client.send(
            "hub_set_message_status",
            "PATCH",
            &path,
            &[],
            Some(&json!({"status": status})),
        )
    }

    fn mark_read(&self, agent: &str, scope: &str) -> ControlResult<()> {
        let body = json!({"agent": agent, "scope": scope});
        self.client
            .send::<Value>(
                "hub_mark_read",
                "POST",
                "/ca/messages/read",
                &[],
                Some(&body),
            )
            .map(|_| ())
    }

    fn send_tagged_message(&self, send: &TaggedSend<'_>) -> ControlResult<Vec<SendOutcome>> {
        let body = json!({
            "from": send.from, "to": send.to, "is_task": send.is_task, "is_wake": send.is_wake,
            "body": send.body, "subject": send.subject, "workspace": send.workspace,
            "task": send.task, "session_id": send.session_id,
        });
        self.client.send(
            "hub_send_tagged_message",
            "POST",
            "/ca/messages/tagged",
            &[],
            Some(&body),
        )
    }

    fn send_session_message(
        &self,
        from: &str,
        session_id: &str,
        to: &[String],
        body: &str,
        subject: Option<&str>,
        workspace: Option<&str>,
        task: Option<&str>,
    ) -> ControlResult<Vec<MessageRecord>> {
        let body = json!({
            "from": from, "session_id": session_id, "to": to, "body": body,
            "subject": subject, "workspace": workspace, "task": task,
        });
        self.client.send(
            "hub_send_session_message",
            "POST",
            "/ca/sessions/messages",
            &[],
            Some(&body),
        )
    }

    fn send_message(
        &self,
        from: &str,
        to: &str,
        kind: &str,
        body: &str,
        subject: Option<&str>,
        workspace: Option<&str>,
        task: Option<&str>,
    ) -> ControlResult<MessageRecord> {
        let body = json!({
            "from": from, "to": to, "kind": kind, "body": body,
            "subject": subject, "workspace": workspace, "task": task,
        });
        self.client
            .send("hub_send_message", "POST", "/ca/messages", &[], Some(&body))
    }

    fn create_work_session(
        &self,
        name: &str,
        member_ids: Option<&[String]>,
        workspace_id: Option<&str>,
    ) -> ControlResult<WorkSessionRecord> {
        let body = json!({"name": name, "member_ids": member_ids, "workspace_id": workspace_id});
        self.client.send(
            "hub_create_work_session",
            "POST",
            "/ca/sessions",
            &[],
            Some(&body),
        )
    }

    fn purge_workspace_transcript(&self, workspace: &str) -> ControlResult<usize> {
        let body = json!({"workspace": workspace});
        self.client.send(
            "settings_purge_workspace_transcript",
            "POST",
            "/ca/settings/danger/purge-transcript",
            &[],
            Some(&body),
        )
    }

    fn purge_workspace_memories(&self, workspace: &str) -> ControlResult<usize> {
        let body = json!({"workspace": workspace});
        self.client.send(
            "settings_purge_workspace_memories",
            "POST",
            "/ca/settings/danger/purge-memories",
            &[],
            Some(&body),
        )
    }

    fn purge_workspace_data(&self, workspace: &str) -> ControlResult<WorkspacePurgeReport> {
        let body = json!({"workspace": workspace});
        self.client.send(
            "settings_purge_workspace_data",
            "POST",
            "/ca/settings/danger/purge-workspace",
            &[],
            Some(&body),
        )
    }

    fn effective_settings(&self, workspace: Option<&str>) -> ControlResult<EffectiveSettings> {
        let query = [("workspace", some(workspace))];
        self.client
            .get("settings_get_effective", "/ca/settings/effective", &query)
    }

    fn settings_load_status(&self) -> ControlResult<LoadStatus> {
        self.client
            .get("settings_get_load_status", "/ca/settings/load-status", &[])
    }

    fn list_profiles(&self) -> ControlResult<Vec<ProfileSnapshot>> {
        self.client
            .get("settings_list_profiles", "/ca/settings/profiles", &[])
    }

    fn list_agent_budgets(&self) -> ControlResult<Vec<BudgetStatus>> {
        self.client.get(
            "settings_list_agent_budgets",
            "/ca/settings/agent-budgets",
            &[],
        )
    }

    fn update_backup_retention(
        &self,
        workspace: Option<&str>,
        retention: u32,
    ) -> ControlResult<EffectiveSettings> {
        let body = json!({"workspace": workspace, "patch": {"backup_retention": retention}});
        self.client
            .send("settings_update", "PATCH", "/ca/settings", &[], Some(&body))
    }

    fn set_default_workspace(&self, workspace: Option<&str>) -> ControlResult<EffectiveSettings> {
        let body = json!({"workspace": workspace});
        self.client.send(
            "settings_set_default_workspace",
            "PUT",
            "/ca/settings/default-workspace",
            &[],
            Some(&body),
        )
    }

    fn set_default_session(
        &self,
        workspace: Option<&str>,
        session: Option<&str>,
    ) -> ControlResult<EffectiveSettings> {
        let body = json!({"workspace": workspace, "session": session});
        self.client.send(
            "settings_set_default_session",
            "PUT",
            "/ca/settings/default-session",
            &[],
            Some(&body),
        )
    }

    fn set_workspace_default_profile(
        &self,
        workspace: &str,
        harness: &str,
        profile: &str,
    ) -> ControlResult<EffectiveSettings> {
        let body = json!({"workspace": workspace, "harness": harness, "profile": profile});
        self.client.send(
            "settings_set_workspace_default_profile",
            "PUT",
            "/ca/settings/workspace-default-profile",
            &[],
            Some(&body),
        )
    }

    fn remove_profile(&self, name: &str) -> ControlResult<Vec<ProfileSnapshot>> {
        let query = [("name", Some(name.to_string()))];
        self.client.send(
            "settings_remove_profile",
            "DELETE",
            "/ca/settings/profiles",
            &query,
            None,
        )
    }

    fn list_settings_backups(&self) -> ControlResult<Vec<String>> {
        self.client
            .get("settings_list_backups", "/ca/settings/backups", &[])
    }

    fn update_tui_settings(&self, patch: &TuiPatch) -> ControlResult<EffectiveSettings> {
        let body = serde_json::to_value(patch).unwrap_or_else(|_| json!({}));
        self.client.send(
            "settings_update_tui",
            "PATCH",
            "/ca/settings/tui",
            &[],
            Some(&body),
        )
    }

    /// One call for the whole reset: control clears every workspace field and the
    /// per-harness profile, model and effort overrides in one save, one backup and
    /// one `workspace-overrides` audit row. Composing it from `reset-field` and the
    /// per-harness DELETE routes would save, back up and audit once per field.
    fn reset_workspace_overrides(&self, workspace: &str) -> ControlResult<EffectiveSettings> {
        let body = json!({"workspace": workspace});
        self.client.send(
            "settings_reset_workspace_overrides",
            "POST",
            "/ca/settings/danger/reset-workspace",
            &[],
            Some(&body),
        )
    }

    fn restore_settings_backup(&self, name: &str) -> ControlResult<String> {
        let body = json!({"name": name});
        self.client.send(
            "settings_restore_backup",
            "POST",
            "/ca/settings/backups/restore",
            &[],
            Some(&body),
        )
    }

    fn quarantine_settings(&self) -> ControlResult<String> {
        self.client.send(
            "settings_quarantine",
            "POST",
            "/ca/settings/quarantine",
            &[],
            None,
        )
    }
}
