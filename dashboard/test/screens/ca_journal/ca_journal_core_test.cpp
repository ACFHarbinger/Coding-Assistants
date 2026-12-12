// Qt-free tests for the ca-journal core: audit event parsing, JournalPanel.tsx's category
// and review rules, and the request paths and bodies.

#include <iostream>
#include <string>

#include "screens/ca_journal/ca_journal_core.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

using namespace rp::dashboard::agents::journal;

void test_parsing() {
  std::vector<AuditEvent> events;
  check(parse_audit_events(R"([{"id":"e1","root_path":"/w","path":"/w/a.txt","operation":"fs.write",
      "observed_at":"2026-12-11T10:00:00Z","process_json":"{}","content_hash":null,"previous_hash":null,
      "event_hash":"0123456789abcdef","status":"pending"},
      {"id":"e2","root_path":"settings","path":"x","operation":"os_tool.proposed","observed_at":"t",
      "process_json":"{}","content_hash":null,"previous_hash":"0123456789abcdef","event_hash":"",
      "status":"approved"}])",
                             events),
        "events parse");
  check(events.size() == 2 && events[0].path == "/w/a.txt" && events[0].content_hash.empty() &&
            events[1].previous_hash == "0123456789abcdef",
        "event fields");
  check(pending_count(events) == 1, "pending count");
  check(hash_snippet(events[0]) == "0123456789" && hash_snippet(events[1]) == "e2", "hash snippet");
  std::string error;
  check(!parse_audit_events(R"({"error":"forbidden"})", events, &error) && !error.empty(),
        "an error object is not a list");
}

void test_rules() {
  check(category("os_tool.run") == "os_tool" && category("FS.write") == "os_tool", "os_tool and fs");
  check(category("budget.exceeded") == "budget" && category("task.done") == "task" &&
            category("oversight.set") == "oversight" && category("settings.write") == "audit",
        "other categories");
  AuditEvent e;
  e.status = "pending";
  e.operation = "fs.write";
  check(can_review(e), "pending fs event is reviewable");
  e.operation = "os_tool.proposed";
  check(!can_review(e), "proposed OS tool runs are decided in the approval dialog");
  e.operation = "fs.write";
  e.status = "approved";
  check(!can_review(e), "already reviewed");
  check(status_tone("pending") == Tone::kWarn && status_tone("quarantined") == Tone::kError &&
            status_tone("approved") == Tone::kOk && status_tone("other") == Tone::kNeutral,
        "status tones");
}

void test_requests() {
  check(audit_path(true) == "/ca/audit?pending_only=true" && audit_path(false) == "/ca/audit?pending_only=false",
        "audit paths");
  check(approve_path("e 1") == "/ca/audit/e%201/approve" && quarantine_path("e1") == "/ca/audit/e1/quarantine",
        "review paths");
  check(append_body("claude", "line \"one\"\nline two") ==
            R"({"agent":"claude","entry":"line \"one\"\nline two"})",
        "append body");
  check(appended_path(R"("/tmp/ca/journals/claude/journal.md")") == "/tmp/ca/journals/claude/journal.md",
        "appended path");
  check(appended_path(R"({"error":"x"})").empty(), "not a path");
}

}  // namespace

int main() {
  test_parsing();
  test_rules();
  test_requests();
  if (g_failures == 0) {
    std::cout << "ca_journal_core_tests: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_journal_core_tests: " << g_failures << " failure(s)\n";
  return 1;
}
