//! Human-gate wake approvals and inbox interactions for the Ratatui TUI client (T4 / #138).
//!
//! Reuses C12 human gate approval mechanisms and audit trails for wake authorization.

use crate::control::{message_status, Control, ControlError, MessageRecord, PendingGateApproval};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum ChatViewMode {
    #[default]
    SessionMessages,
    HumanInbox,
    PendingApprovals,
    MemorySearch,
}

impl ChatViewMode {
    pub fn next(self) -> Self {
        match self {
            ChatViewMode::SessionMessages => ChatViewMode::HumanInbox,
            ChatViewMode::HumanInbox => ChatViewMode::PendingApprovals,
            ChatViewMode::PendingApprovals => ChatViewMode::MemorySearch,
            ChatViewMode::MemorySearch => ChatViewMode::SessionMessages,
        }
    }

    pub fn label(self) -> &'static str {
        match self {
            ChatViewMode::SessionMessages => "Messages",
            ChatViewMode::HumanInbox => "Inbox",
            ChatViewMode::PendingApprovals => "Wake Gates",
            ChatViewMode::MemorySearch => "Memory",
        }
    }

    pub fn title(self) -> &'static str {
        match self {
            ChatViewMode::SessionMessages => "Session Message Stream",
            ChatViewMode::HumanInbox => "Human Direct Inbox",
            ChatViewMode::PendingApprovals => "Pending Wake Gate Approvals",
            ChatViewMode::MemorySearch => "Shared Agentic Memory Search",
        }
    }
}

#[derive(Debug, Default)]
pub struct ApprovalsState {
    pub selected_approval_index: usize,
    pub selected_inbox_index: usize,
    pub chat_view_mode: ChatViewMode,
}

impl ApprovalsState {
    pub fn select_next_approval(&mut self, total: usize) {
        if total > 0 {
            self.selected_approval_index = (self.selected_approval_index + 1) % total;
        }
    }

    pub fn select_prev_approval(&mut self, total: usize) {
        if total > 0 {
            if self.selected_approval_index == 0 {
                self.selected_approval_index = total - 1;
            } else {
                self.selected_approval_index -= 1;
            }
        }
    }

    pub fn select_next_inbox(&mut self, total: usize) {
        if total > 0 {
            self.selected_inbox_index = (self.selected_inbox_index + 1) % total;
        }
    }

    pub fn select_prev_inbox(&mut self, total: usize) {
        if total > 0 {
            if self.selected_inbox_index == 0 {
                self.selected_inbox_index = total - 1;
            } else {
                self.selected_inbox_index -= 1;
            }
        }
    }

    pub fn resolve_selected(
        &mut self,
        store: &dyn Control,
        pending_gates: &[PendingGateApproval],
        approve: bool,
    ) -> Result<PendingGateApproval, ControlError> {
        let gate = pending_gates
            .get(self.selected_approval_index)
            .ok_or_else(|| no_selection("No pending gate selected"))?;
        let resolved = store.resolve_gate_approval(&gate.id, approve)?;
        if self.selected_approval_index > 0
            && self.selected_approval_index >= pending_gates.len().saturating_sub(1)
        {
            self.selected_approval_index = self.selected_approval_index.saturating_sub(1);
        }
        Ok(resolved)
    }

    pub fn mark_selected_inbox_acked(
        &mut self,
        store: &dyn Control,
        inbox_messages: &[MessageRecord],
    ) -> Result<MessageRecord, ControlError> {
        let msg = inbox_messages
            .get(self.selected_inbox_index)
            .ok_or_else(|| no_selection("No inbox message selected"))?;
        let updated = store.set_message_status(&msg.id, message_status::ACKED)?;
        let _ = store.mark_read("human", &format!("channel:dm-{}", msg.from_agent));
        Ok(updated)
    }
}

/// The hub's `NotFound` wording (`not found: …`) for an empty selection.
fn no_selection(what: &str) -> ControlError {
    ControlError::Refused {
        status: 404,
        message: format!("not found: {what}"),
    }
}
