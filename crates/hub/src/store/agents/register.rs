//! Registering new agent identities (e.g. team-namespaced ids like `cross/claude`).

use super::super::*;

/// Longest accepted agent id, in characters.
const MAX_AGENT_ID_LEN: usize = 64;

/// An id is one or two `/`-separated segments (`<name>` or `<team>/<name>`).
/// Each segment starts with `[a-z0-9]` and continues with `[a-z0-9._-]`.
fn validate_agent_id(id: &str) -> Result<(), HubError> {
    if id.is_empty() || id.chars().count() > MAX_AGENT_ID_LEN {
        return Err(HubError::Invalid(format!(
            "agent id must be 1-{MAX_AGENT_ID_LEN} characters"
        )));
    }
    let segments: Vec<&str> = id.split('/').collect();
    if segments.len() > 2 {
        return Err(HubError::Invalid(
            "agent id may contain at most one '/' (<team>/<name>)".into(),
        ));
    }
    for segment in segments {
        let mut chars = segment.chars();
        let valid_first = chars
            .next()
            .is_some_and(|c| c.is_ascii_lowercase() || c.is_ascii_digit());
        let valid_rest = chars
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || matches!(c, '.' | '_' | '-'));
        if !valid_first || !valid_rest {
            return Err(HubError::Invalid(format!(
                "agent id '{id}' must use lowercase letters, digits, '.', '_' or '-' in each segment"
            )));
        }
    }
    Ok(())
}

impl HubStore {
    /// Registers a new agent identity with a fixed display name.
    ///
    /// Idempotent when `id` already exists with the same display name.
    /// Fails if `id` exists with a different name, or if the display name is
    /// already used by another agent. The name is stored as a custom display
    /// name so later harness `upsert_agent` calls do not overwrite it.
    pub fn register_agent(&self, id: &str, display_name: &str) -> Result<AgentRecord, HubError> {
        validate_agent_id(id)?;
        let trimmed = display_name.trim();
        if trimmed.is_empty() {
            return Err(HubError::Invalid("display name cannot be empty".into()));
        }
        if trimmed.chars().count() > 64 {
            return Err(HubError::Invalid(
                "display name exceeds maximum length of 64 characters".into(),
            ));
        }

        let agents = self.list_agents()?;
        if let Some(existing) = agents.iter().find(|a| a.id == id) {
            if existing.display_name == trimmed {
                return Ok(existing.clone());
            }
            return Err(HubError::Invalid(format!(
                "agent '{id}' is already registered as '{}'",
                existing.display_name
            )));
        }
        if let Some(collision) = agents
            .iter()
            .find(|a| a.display_name.eq_ignore_ascii_case(trimmed))
        {
            return Err(HubError::Invalid(format!(
                "display name '{trimmed}' is already in use by agent '{}'",
                collision.id
            )));
        }

        self.conn.execute(
            "INSERT INTO agents (id, display_name, created_at, custom_display_name)
             VALUES (?1, ?2, ?3, 1)",
            params![id, trimmed, Utc::now().to_rfc3339()],
        )?;
        self.record_settings_audit_event(
            &format!("agent.{id}.register"),
            id,
            &format!("register:{trimmed}"),
        )?;

        self.list_agents()?
            .into_iter()
            .find(|a| a.id == id)
            .ok_or_else(|| HubError::NotFound(id.to_string()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn register_agent_adds_namespaced_identity() {
        let dir = tempdir().unwrap();
        let store = HubStore::open(dir.path()).unwrap();

        let record = store
            .register_agent("cross/claude", "Claude Cross")
            .unwrap();
        assert_eq!(record.id, "cross/claude");
        assert_eq!(record.display_name, "Claude Cross");
        assert!(record.custom_display_name);
        assert!(!record.team_member);
        assert!(store
            .list_agents()
            .unwrap()
            .iter()
            .any(|a| a.id == "cross/claude"));
    }

    #[test]
    fn register_agent_is_idempotent_for_same_name() {
        let dir = tempdir().unwrap();
        let store = HubStore::open(dir.path()).unwrap();

        let first = store.register_agent("cross/kimi", "Kimi Cross").unwrap();
        let again = store.register_agent("cross/kimi", "  Kimi Cross ").unwrap();
        assert_eq!(first.created_at, again.created_at);
        let count = store
            .list_agents()
            .unwrap()
            .iter()
            .filter(|a| a.id == "cross/kimi")
            .count();
        assert_eq!(count, 1);
    }

    #[test]
    fn register_agent_rejects_conflicts() {
        let dir = tempdir().unwrap();
        let store = HubStore::open(dir.path()).unwrap();
        store
            .register_agent("cross/claude", "Claude Cross")
            .unwrap();

        let renamed = store
            .register_agent("cross/claude", "Other Name")
            .unwrap_err();
        assert!(matches!(renamed, HubError::Invalid(msg) if msg.contains("already registered")));

        let collision = store
            .register_agent("ggwall/claude", "claude cross")
            .unwrap_err();
        assert!(
            matches!(collision, HubError::Invalid(msg) if msg.contains("already in use by agent 'cross/claude'"))
        );
    }

    #[test]
    fn register_agent_rejects_bad_ids_and_names() {
        let dir = tempdir().unwrap();
        let store = HubStore::open(dir.path()).unwrap();

        for bad in [
            "",
            "Cross/Claude",
            "a/b/c",
            "cross/",
            "/claude",
            "cross claude",
        ] {
            assert!(
                matches!(store.register_agent(bad, "X"), Err(HubError::Invalid(_))),
                "id {bad:?} should be rejected"
            );
        }
        assert!(matches!(
            store.register_agent("cross/gemini", "   "),
            Err(HubError::Invalid(_))
        ));
        assert!(matches!(
            store.register_agent("cross/gemini", &"x".repeat(65)),
            Err(HubError::Invalid(_))
        ));
    }
}
