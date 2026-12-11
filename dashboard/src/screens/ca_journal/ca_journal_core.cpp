#include "ca_journal_core.hpp"

#include <cctype>

#include "core/json/json_util.hpp"

namespace rp::dashboard::agents::journal {

namespace ju = rp::dashboard::json_util;

namespace {

std::string field(const ju::JsonValue& object, const char* key) {
  const ju::JsonValue* value = object.find(key);
  return value && value->is_string() ? value->as_string() : std::string();
}

std::string lower(std::string text) {
  for (char& c : text) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return text;
}

bool starts_with(const std::string& text, const char* prefix) { return text.rfind(prefix, 0) == 0; }

std::string json_text(const std::string& text) { return ju::json_stringify(ju::JsonValue(text)); }

}  // namespace

bool parse_audit_events(const std::string& body, std::vector<AuditEvent>& out, std::string* error) {
  out.clear();
  ju::JsonValue root;
  std::string parse_error;
  if (!ju::json_parse(body, root, &parse_error)) {
    if (error) *error = "reply is not JSON: " + parse_error;
    return false;
  }
  if (!root.is_array()) {
    if (error) *error = "reply is not a JSON array";
    return false;
  }
  for (const ju::JsonValue& item : *root.as_array()) {
    if (!item.is_object()) continue;
    AuditEvent e;
    e.id = field(item, "id");
    e.root_path = field(item, "root_path");
    e.path = field(item, "path");
    e.operation = field(item, "operation");
    e.observed_at = field(item, "observed_at");
    e.process_json = field(item, "process_json");
    e.content_hash = field(item, "content_hash");
    e.previous_hash = field(item, "previous_hash");
    e.event_hash = field(item, "event_hash");
    e.status = field(item, "status");
    if (!e.id.empty()) out.push_back(std::move(e));
  }
  return true;
}

std::string audit_path(bool pending_only) {
  return pending_only ? "/ca/audit?pending_only=true" : "/ca/audit?pending_only=false";
}

std::string approve_path(const std::string& event_id) {
  return "/ca/audit/" + ju::url_encode(event_id) + "/approve";
}

std::string quarantine_path(const std::string& event_id) {
  return "/ca/audit/" + ju::url_encode(event_id) + "/quarantine";
}

std::string append_body(const std::string& agent, const std::string& entry) {
  return "{\"agent\":" + json_text(agent) + ",\"entry\":" + json_text(entry) + "}";
}

std::string appended_path(const std::string& body) {
  ju::JsonValue root;
  if (!ju::json_parse(body, root) || !root.is_string()) return {};
  return root.as_string();
}

std::string category(const std::string& operation) {
  const std::string op = lower(operation);
  if (starts_with(op, "os_tool") || starts_with(op, "fs")) return "os_tool";
  if (starts_with(op, "budget")) return "budget";
  if (starts_with(op, "task")) return "task";
  if (starts_with(op, "oversight")) return "oversight";
  return "audit";
}

bool can_review(const AuditEvent& event) {
  return event.status == "pending" && event.operation != "os_tool.proposed";
}

Tone status_tone(const std::string& status) {
  if (status == "pending") return Tone::kWarn;
  if (status == "quarantined") return Tone::kError;
  if (status == "approved") return Tone::kOk;
  return Tone::kNeutral;
}

std::string hash_snippet(const AuditEvent& event) {
  if (!event.event_hash.empty()) return event.event_hash.substr(0, 10);
  return event.id.substr(0, 8);
}

int pending_count(const std::vector<AuditEvent>& events) {
  int count = 0;
  for (const AuditEvent& event : events) count += event.status == "pending" ? 1 : 0;
  return count;
}

}  // namespace rp::dashboard::agents::journal
