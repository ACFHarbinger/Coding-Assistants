#pragma once

// Qt-free core for the native Report screen (#230), ported from
// dashboard/src/screens/Report.tsx: GET /metrics and GET /workflows/check
// parsing plus the shared money / win-rate formatters.

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::report {

struct Telemetry {
  int64_t runs = 0;
  int64_t wins = 0;
  int64_t losses = 0;
  std::optional<double> win_rate;
  int64_t events = 0;
  std::string source;
};

struct LedgerSummary {
  int64_t gross_cents = 0;
  int64_t cost_cents = 0;
  int64_t net_cents = 0;
  int64_t entries = 0;
};

struct Metrics {
  Telemetry telemetry;
  LedgerSummary ledger;
  std::string markdown;
  std::string disclaimer;
};

struct WorkflowItem {
  std::string name;
  std::string format;
  std::vector<std::string> issues;
};

struct WorkflowCheck {
  bool ok = false;
  std::vector<WorkflowItem> workflows;
};

bool parse_metrics(const json_lite::Value& root, Metrics& out);
bool parse_workflow_check(const json_lite::Value& root, WorkflowCheck& out);

std::string money(int64_t cents);
std::string format_win_rate(const std::optional<double>& rate);

// One summary line: "3 runs · 2 wins · 1 losses · 66.7% · 12 events · source local".
std::string summarize_telemetry(const Telemetry& t);

// One summary line: "Gross $10.00 · cost $2.00 · net $8.00 · 4 ledger entries".
std::string summarize_ledger(const LedgerSummary& l);

}  // namespace rp::dashboard::report
