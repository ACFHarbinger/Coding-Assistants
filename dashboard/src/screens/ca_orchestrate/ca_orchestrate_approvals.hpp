#pragma once

// Qt-free core of ca-orchestrate's approval dialogs.
//
// OS tool approvals (OsToolApprovalModal.tsx, osToolProposal.ts): pending `os_tool.proposed`
// rows of GET /ca/audit?pending_only=true; approving runs POST /ca/os-tool/approve
// {audit_id}, rejecting quarantines the row (POST /ca/audit/{id}/quarantine) and runs nothing.
//
// Gate approvals: a workflow task waits in input_required or auth_required while a
// human-gated wake on its handoff is pending (store/tasks.py aggregate_wait_status). The
// human decision is POST /ca/wakes/{id}/resolve {status: delivered|cancelled}; the waiting
// tasks come from GET /ca/tasks and the wakes from GET /ca/wakes?pending_only=true. The
// standing and effective oversight roles come from GET /ca/agents (control has no oversight
// read route; its /ca/oversight rows are standing-role writes, made in Settings).
//
// Gated sends: a send held by a role's gate (store/roles.py pending_gate_approvals) waits in
// GET /ca/roles/gate-approvals?status=pending; POST /ca/roles/gate-approvals/resolve
// {id, approve} delivers it or tells the sender it was rejected (hub_resolve_gate_approval).

#include <cstdint>
#include <string>
#include <vector>

#include "screens/ca_tasks/ca_tasks_core.hpp"

namespace rp::dashboard::ca_orchestrate {

// ---- OS tool proposals -----------------------------------------------------------------

struct AuditEvent {
  std::string id;
  std::string root_path;
  std::string path;
  std::string operation;
  std::string observed_at;
  std::string process_json;
  std::string status;
};

bool parse_audit_events(const std::string& body, std::vector<AuditEvent>& out,
                        std::string* error = nullptr);

struct OsToolProposal {
  std::string id;
  std::string program;
  std::vector<std::string> args;
  std::string cwd;
  std::string unreadable;  // set when the stored command must not be approved
};

// osToolProposal.ts pendingOsToolProposals: pending `os_tool.proposed` rows only, each
// argument kept separate.
std::vector<OsToolProposal> pending_os_tool_proposals(const std::vector<AuditEvent>& events);

inline constexpr const char* kPendingAuditPath = "/ca/audit?pending_only=true";
inline constexpr const char* kOsToolApprovePath = "/ca/os-tool/approve";
std::string os_tool_approve_body(const std::string& audit_id);
std::string quarantine_path(const std::string& audit_id);

// ---- Gates -----------------------------------------------------------------------------

struct Wake {
  std::string id;
  std::string target_agent;
  std::string message_id;  // "" when none
  std::string reason;
  std::string status;
  bool requires_human_gate = false;
  std::string created_at;
};

bool parse_wakes(const std::string& body, std::vector<Wake>& out, std::string* error = nullptr);

inline constexpr const char* kPendingWakesPath = "/ca/wakes?pending_only=true";
inline constexpr const char* kGatedTasksPath = "/ca/tasks";
std::string wake_resolve_path(const std::string& wake_id);
// {status}: "delivered" approves the gate, "cancelled" rejects it.
std::string wake_resolve_body(bool approve);

// The task a wake gates, from the reason a workflow handoff writes ("task <id> <label>").
// "" for other wakes.
std::string task_of_wake(const Wake& wake);

struct GateRow {
  ca_tasks::TaskRecord task;
  std::vector<Wake> wakes;  // its pending human-gated wakes
};

struct Gates {
  std::vector<GateRow> tasks;       // input_required / auth_required tasks
  std::vector<Wake> other_wakes;    // pending human-gated wakes of no listed task
};

Gates build_gates(const std::vector<ca_tasks::TaskRecord>& tasks, const std::vector<Wake>& wakes);

// ---- Gated sends ------------------------------------------------------------------------

struct GateApproval {
  std::string id;
  std::string subject;
  std::string from_agent;
  std::vector<std::string> to_agents;
  bool is_task = false;
  bool is_wake = false;
  std::string body;
  std::string reason;
  std::string status;
  std::string created_at;
};

bool parse_gate_approvals(const std::string& body, std::vector<GateApproval>& out,
                          std::string* error = nullptr);

inline constexpr const char* kPendingGateApprovalsPath = "/ca/roles/gate-approvals?status=pending";
inline constexpr const char* kGateApprovalResolvePath = "/ca/roles/gate-approvals/resolve";
std::string gate_approval_resolve_body(const std::string& id, bool approve);

// ---- Oversight roles -------------------------------------------------------------------

struct OversightRow {
  std::string agent_id;
  std::string display_name;
  std::string standing_role;   // "" when none
  std::string effective_role;  // "" when none
};

// GET /ca/agents: agents with a standing or effective oversight role.
bool parse_oversight(const std::string& body, std::vector<OversightRow>& out,
                     std::string* error = nullptr);

}  // namespace rp::dashboard::ca_orchestrate
