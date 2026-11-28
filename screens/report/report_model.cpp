#include "report_model.hpp"

#include <cstdio>

namespace rp::dashboard::report {

std::string money(int64_t cents) {
  const int64_t abs_c = cents < 0 ? -cents : cents;
  char buf[40];
  std::snprintf(buf, sizeof(buf), "%s$%lld.%02lld", cents < 0 ? "-" : "",
                static_cast<long long>(abs_c / 100), static_cast<long long>(abs_c % 100));
  return buf;
}

std::string format_win_rate(const std::optional<double>& rate) {
  if (!rate.has_value()) return "no finished runs";
  char buf[32];
  std::snprintf(buf, sizeof(buf), "%.1f%%", *rate * 100.0);
  return buf;
}

bool parse_metrics(const json_lite::Value& root, Metrics& out) {
  if (!root.is_object()) return false;
  out = Metrics{};
  if (const auto* t = root.find("telemetry")) {
    out.telemetry.runs = t->int_or("runs");
    out.telemetry.wins = t->int_or("wins");
    out.telemetry.losses = t->int_or("losses");
    if (const auto* v = t->find("win_rate")) {
      if (v->is_number()) {
        out.telemetry.win_rate = v->type == json_lite::Value::Type::Int
                                      ? static_cast<double>(v->int_val)
                                      : v->double_val;
      }
    }
    out.telemetry.events = t->int_or("events");
    out.telemetry.source = t->string_or("source");
  }
  if (const auto* l = root.find("ledger")) {
    out.ledger.gross_cents = l->int_or("gross_cents");
    out.ledger.cost_cents = l->int_or("cost_cents");
    out.ledger.net_cents = l->int_or("net_cents");
    out.ledger.entries = l->int_or("entries");
  }
  out.markdown = root.string_or("markdown");
  out.disclaimer = root.string_or("disclaimer");
  return true;
}

bool parse_workflow_check(const json_lite::Value& root, WorkflowCheck& out) {
  if (!root.is_object()) return false;
  out = WorkflowCheck{};
  out.ok = root.bool_or("ok");
  if (const auto* ws = root.find("workflows")) {
    if (ws->is_array()) {
      for (const auto& w : ws->arr_val) {
        WorkflowItem item;
        item.name = w.string_or("name");
        item.format = w.string_or("format");
        if (const auto* iss = w.find("issues")) {
          if (iss->is_array()) {
            for (const auto& i : iss->arr_val) {
              if (i.is_string()) item.issues.push_back(i.str_val);
            }
          }
        }
        out.workflows.push_back(std::move(item));
      }
    }
  }
  return true;
}

std::string summarize_telemetry(const Telemetry& t) {
  char buf[256];
  std::snprintf(buf, sizeof(buf), "%lld runs · %lld wins · %lld losses · %s · %lld events · source %s",
                static_cast<long long>(t.runs), static_cast<long long>(t.wins),
                static_cast<long long>(t.losses), format_win_rate(t.win_rate).c_str(),
                static_cast<long long>(t.events), t.source.c_str());
  return buf;
}

std::string summarize_ledger(const LedgerSummary& l) {
  char buf[256];
  std::snprintf(buf, sizeof(buf), "Gross %s · cost %s · net %s · %lld ledger entries",
                money(l.gross_cents).c_str(), money(l.cost_cents).c_str(), money(l.net_cents).c_str(),
                static_cast<long long>(l.entries));
  return buf;
}

}  // namespace rp::dashboard::report
