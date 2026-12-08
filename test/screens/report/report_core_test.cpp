// Qt-free ctest for the Report screen core (#230).

#include <cstdlib>
#include <iostream>
#include <string>

#include "core/json/json_lite.hpp"
#include "screens/report/report_model.hpp"

using namespace rp::dashboard::report;
using rp::dashboard::json_lite::Value;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main() {
  const std::string metrics_body = R"({
    "telemetry": {"runs": 3, "wins": 2, "losses": 1, "win_rate": 0.6667, "events": 42, "source": "local"},
    "ledger": {"gross_cents": 1000, "cost_cents": 250, "net_cents": 750, "entries": 2},
    "markdown": "# Weekly\n...", "disclaimer": "advisory"
  })";
  Value root;
  expect(rp::dashboard::json_lite::parse(metrics_body, root), "parse metrics");
  Metrics m;
  expect(parse_metrics(root, m), "parse metrics struct");
  expect(m.telemetry.runs == 3 && m.ledger.net_cents == 750, "nested fields");
  expect(format_win_rate(m.telemetry.win_rate) == "66.7%", "rate format");
  expect(money(1000) == "$10.00", "money");
  expect(summarize_telemetry(m.telemetry).find("3 runs") == 0, "telemetry summary");
  expect(summarize_ledger(m.ledger).find("net $7.50") != std::string::npos, "ledger summary");

  const std::string check_body = R"({
    "ok": false,
    "workflows": [
      {"name": "card_art", "format": "rp-card@1", "issues": []},
      {"name": "boss_art", "format": "rp-boss@2", "issues": ["missing seed", "bad prompt"]}
    ]
  })";
  expect(rp::dashboard::json_lite::parse(check_body, root), "parse check");
  WorkflowCheck c;
  expect(parse_workflow_check(root, c), "parse check struct");
  expect(!c.ok && c.workflows.size() == 2, "workflow rows");
  expect(c.workflows[1].issues.size() == 2, "workflow issues");
  expect(!parse_workflow_check(Value::null(), c), "reject non-object");
  std::cout << "report_core_test OK\n";
  return 0;
}
