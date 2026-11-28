#include "stats_model.hpp"

#include <cstdio>

namespace rp::dashboard::stats {

bool parse_stats_report(const json_lite::Value& root, StatsReport& out) {
  if (!root.is_object()) return false;
  out = StatsReport{};
  out.events = root.int_or("events");
  out.runs = root.int_or("runs");
  out.wins = root.int_or("wins");
  out.losses = root.int_or("losses");
  out.fights = root.int_or("fights");
  if (const auto* v = root.find("win_rate")) {
    if (v->is_number()) {
      out.win_rate = v->type == json_lite::Value::Type::Int
                         ? static_cast<double>(v->int_val)
                         : v->double_val;
    }
  }
  if (const auto* cards = root.find("cards")) {
    if (cards->is_array()) {
      for (const auto& c : cards->arr_val) {
        out.cards.push_back({c.string_or("id"), c.int_or("count")});
      }
    }
  }
  if (const auto* bands = root.find("bands")) {
    if (bands->is_array()) {
      for (const auto& b : bands->arr_val) {
        out.bands.push_back({b.int_or("band"), b.int_or("count")});
      }
    }
  }
  if (const auto* enc = root.find("encounters")) {
    if (enc->is_array()) {
      for (const auto& e : enc->arr_val) {
        out.encounters.push_back({e.string_or("id"), e.int_or("wins"), e.int_or("losses")});
      }
    }
  }
  out.rejected_lines = root.int_or("rejected_lines");
  out.source = root.string_or("source");
  if (const auto* bench = root.find("benchmarks")) {
    if (bench->is_array()) {
      for (const auto& b : bench->arr_val) {
        BenchmarkRow row;
        row.name = b.string_or("name");
        if (const auto* g = b.find("games_per_min")) {
          row.games_per_min = g->type == json_lite::Value::Type::Int
                                  ? static_cast<double>(g->int_val)
                                  : g->double_val;
        }
        row.lines = b.int_or("lines");
        row.verdict = b.string_or("verdict");
        row.source = b.string_or("source");
        out.benchmarks.push_back(std::move(row));
      }
    }
  }
  out.disclaimer = root.string_or("disclaimer");
  return true;
}

std::string format_win_rate(const std::optional<double>& rate) {
  if (!rate.has_value()) return "no finished runs";
  char buf[32];
  std::snprintf(buf, sizeof(buf), "%.1f%%", *rate * 100.0);
  return buf;
}

std::string format_encounter_rate(int64_t wins, int64_t losses) {
  const int64_t total = wins + losses;
  if (total <= 0) return "—";
  char buf[32];
  std::snprintf(buf, sizeof(buf), "%lld%%", static_cast<long long>((wins * 100) / total));
  return buf;
}

json_lite::Value build_ingest_payload(const std::string& text, const std::string& path) {
  std::vector<std::pair<std::string, json_lite::Value>> fields;
  if (!text.empty()) fields.emplace_back("text", json_lite::Value::string(text));
  if (!path.empty()) fields.emplace_back("path", json_lite::Value::string(path));
  return json_lite::Value::object(std::move(fields));
}

}  // namespace rp::dashboard::stats
