#pragma once

// Qt-free core of the "ca-journal" screen (lane S1): the Journal tab of the Tauri app's
// Chat & Memory view (governance/JournalPanel.tsx, messager/useJournalAudit.ts), which lists
// the audit chain's events for review, plus the agents' private journals.
// Routes: GET /ca/audit?pending_only=, POST /ca/audit/{id}/approve|quarantine (overseer),
// POST /ca/journal {agent, entry}.

#include <string>
#include <vector>

namespace rp::dashboard::agents::journal {

// One audit_events row (control/src/agents/store/audit.py).
struct AuditEvent {
  std::string id;
  std::string root_path;
  std::string path;
  std::string operation;
  std::string observed_at;
  std::string process_json;
  std::string content_hash;
  std::string previous_hash;
  std::string event_hash;
  std::string status;  // pending, approved, quarantined
};

enum class Tone { kWarn, kError, kOk, kNeutral };

bool parse_audit_events(const std::string& body, std::vector<AuditEvent>& out,
                        std::string* error = nullptr);

std::string audit_path(bool pending_only);  // GET /ca/audit?pending_only=true|false
std::string approve_path(const std::string& event_id);
std::string quarantine_path(const std::string& event_id);
std::string append_body(const std::string& agent, const std::string& entry);
// The journal file path POST /ca/journal answers with (a JSON string); "" if not one.
std::string appended_path(const std::string& body);

// JournalPanel.tsx getCategoryPill: os_tool, budget, task, oversight, else audit.
std::string category(const std::string& operation);
// Approve and quarantine are offered for pending events, except os_tool.proposed, which is
// decided in the tool approval dialog.
bool can_review(const AuditEvent& event);
Tone status_tone(const std::string& status);
// The first 10 characters of the event hash, else the first 8 of the id.
std::string hash_snippet(const AuditEvent& event);
int pending_count(const std::vector<AuditEvent>& events);

}  // namespace rp::dashboard::agents::journal
