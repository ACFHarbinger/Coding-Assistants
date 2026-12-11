#include "screens/ca_orchestrate/ca_orchestrate_approvals.hpp"

#include "core/json/json_util.hpp"
#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard::ca_orchestrate {

namespace ov = ca_overview_ops;
using json_util::JsonObject;
using json_util::JsonValue;

// ---- OS tool proposals -----------------------------------------------------------------

bool parse_audit_events(const std::string& body, std::vector<AuditEvent>& out, std::string* error) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_array()) {
    if (error) *error = "audit events: the reply is not a JSON array";
    return false;
  }
  out.clear();
  for (const JsonValue& item : *value.as_array()) {
    if (!item.is_object()) continue;
    out.push_back(AuditEvent{ov::str_at(item, "id"), ov::str_at(item, "root_path"),
                             ov::str_at(item, "path"), ov::str_at(item, "operation"),
                             ov::str_at(item, "observed_at"), ov::str_at(item, "process_json"),
                             ov::str_at(item, "status")});
  }
  return true;
}

namespace {

OsToolProposal unread(const AuditEvent& event, const std::string& reason) {
  return OsToolProposal{event.id, {}, {}, event.path, reason};
}

// osToolProposal.ts readProposal.
OsToolProposal read_proposal(const AuditEvent& event) {
  JsonValue parsed;
  if (!json_util::json_parse(event.process_json, parsed)) {
    return unread(event, "The stored command is not valid JSON.");
  }
  // JavaScript's typeof is "object" for arrays too, so an array reaches the kind check.
  if (!parsed.is_object() && !parsed.is_array()) return unread(event, "The stored command is not a JSON object.");
  const JsonValue* kind = parsed.find("kind");
  if (!kind || !kind->is_string() || kind->as_string() != "os_tool") {
    return unread(event, "The stored command is not an os_tool record.");
  }
  const JsonValue* cmdline = parsed.find("cmdline");
  bool readable = cmdline && cmdline->is_array() && !cmdline->as_array()->empty();
  if (readable) {
    for (const JsonValue& part : *cmdline->as_array()) {
      if (!part.is_string() || part.as_string().empty()) readable = false;
    }
  }
  if (!readable) return unread(event, "The stored command line is missing or contains an empty part.");
  OsToolProposal out;
  out.id = event.id;
  const auto& parts = *cmdline->as_array();
  out.program = parts.front().as_string();
  for (size_t i = 1; i < parts.size(); ++i) out.args.push_back(parts[i].as_string());
  const std::string cwd = ov::str_at(parsed, "cwd");
  out.cwd = cwd.empty() ? event.path : cwd;
  return out;
}

}  // namespace

std::vector<OsToolProposal> pending_os_tool_proposals(const std::vector<AuditEvent>& events) {
  std::vector<OsToolProposal> out;
  for (const AuditEvent& event : events) {
    if (event.operation != "os_tool.proposed" || event.status != "pending") continue;
    out.push_back(read_proposal(event));
  }
  return out;
}

std::string os_tool_approve_body(const std::string& audit_id) {
  return json_util::json_stringify(JsonValue(JsonObject{{"audit_id", JsonValue(audit_id)}}));
}

std::string quarantine_path(const std::string& audit_id) {
  return "/ca/audit/" + ov::path_segment(audit_id) + "/quarantine";
}

// ---- Gates -----------------------------------------------------------------------------

bool parse_wakes(const std::string& body, std::vector<Wake>& out, std::string* error) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_array()) {
    if (error) *error = "wakes: the reply is not a JSON array";
    return false;
  }
  out.clear();
  for (const JsonValue& item : *value.as_array()) {
    if (!item.is_object()) continue;
    out.push_back(Wake{ov::str_at(item, "id"), ov::str_at(item, "target_agent"),
                       ov::str_at(item, "message_id"), ov::str_at(item, "reason"),
                       ov::str_at(item, "status"), ov::bool_at(item, "requires_human_gate"),
                       ov::str_at(item, "created_at")});
  }
  return true;
}

std::string wake_resolve_path(const std::string& wake_id) {
  return "/ca/wakes/" + ov::path_segment(wake_id) + "/resolve";
}

std::string wake_resolve_body(bool approve) {
  return json_util::json_stringify(
      JsonValue(JsonObject{{"status", JsonValue(approve ? "delivered" : "cancelled")}}));
}

// ---- Gated sends ------------------------------------------------------------------------

bool parse_gate_approvals(const std::string& body, std::vector<GateApproval>& out, std::string* error) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_array()) {
    if (error) *error = "gated sends: the reply is not a JSON array";
    return false;
  }
  out.clear();
  for (const JsonValue& item : *value.as_array()) {
    if (!item.is_object()) continue;
    GateApproval row;
    row.id = ov::str_at(item, "id");
    row.subject = ov::str_at(item, "subject");
    row.from_agent = ov::str_at(item, "from_agent");
    for (const JsonValue& to : ov::array_at(item, "to_agents")) {
      if (to.is_string()) row.to_agents.push_back(to.as_string());
    }
    row.is_task = ov::bool_at(item, "is_task");
    row.is_wake = ov::bool_at(item, "is_wake");
    row.body = ov::str_at(item, "body");
    row.reason = ov::str_at(item, "reason");
    row.status = ov::str_at(item, "status");
    row.created_at = ov::str_at(item, "created_at");
    if (!row.id.empty()) out.push_back(std::move(row));
  }
  return true;
}

std::string gate_approval_resolve_body(const std::string& id, bool approve) {
  return json_util::json_stringify(JsonValue(JsonObject{{"id", JsonValue(id)}, {"approve", JsonValue(approve)}}));
}

std::string task_of_wake(const Wake& wake) {
  const std::string prefix = "task ";
  if (wake.reason.rfind(prefix, 0) != 0) return {};
  const size_t end = wake.reason.find(' ', prefix.size());
  if (end == std::string::npos) return {};
  return wake.reason.substr(prefix.size(), end - prefix.size());
}

Gates build_gates(const std::vector<ca_tasks::TaskRecord>& tasks, const std::vector<Wake>& wakes) {
  Gates gates;
  for (const auto& task : tasks) {
    if (task.status == "input_required" || task.status == "auth_required") {
      gates.tasks.push_back(GateRow{task, {}});
    }
  }
  for (const Wake& wake : wakes) {
    if (wake.status != "pending" || !wake.requires_human_gate) continue;
    const std::string task_id = task_of_wake(wake);
    GateRow* owner = nullptr;
    for (auto& row : gates.tasks) {
      if (!task_id.empty() && row.task.id == task_id) owner = &row;
    }
    if (owner) {
      owner->wakes.push_back(wake);
    } else {
      gates.other_wakes.push_back(wake);
    }
  }
  return gates;
}

// ---- Oversight roles -------------------------------------------------------------------

bool parse_oversight(const std::string& body, std::vector<OversightRow>& out, std::string* error) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_array()) {
    if (error) *error = "agents: the reply is not a JSON array";
    return false;
  }
  out.clear();
  for (const JsonValue& item : *value.as_array()) {
    if (!item.is_object()) continue;
    OversightRow row;
    row.agent_id = ov::str_at(item, "id");
    row.display_name = ov::str_at(item, "display_name", row.agent_id);
    row.standing_role = ov::str_at(item, "oversight_role");
    row.effective_role = ov::str_at(item, "effective_oversight_role");
    if (row.standing_role.empty() && row.effective_role.empty()) continue;
    out.push_back(std::move(row));
  }
  return true;
}

}  // namespace rp::dashboard::ca_orchestrate
