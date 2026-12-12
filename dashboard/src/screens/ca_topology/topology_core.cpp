// Qt-free core of ca-topology: data, graph, scene layout and camera (lane S5).

#include "topology_core.hpp"

#include <algorithm>
#include <charconv>
#include <cstdio>
#include <cmath>
#include <map>
#include <set>
#include <tuple>

namespace rp::dashboard::ca_topology {

namespace {

using json_util::JsonArray;
using json_util::JsonObject;
using json_util::JsonValue;

constexpr const char* kEmDash = "\xE2\x80\x94";      // —
constexpr const char* kArrow = "\xE2\x86\x92";       // →
constexpr const char* kAtLeast = "\xE2\x89\xA5 ";    // "≥ "
constexpr const char* kMiddleDot = " \xC2\xB7 ";     // " · "
constexpr const char* kLifetimeBucket = "lifetime (not windowed)";
constexpr double kPi = 3.14159265358979323846;
constexpr int64_t kHourMs = 3600LL * 1000LL;
constexpr int64_t kDayMs = 24LL * kHourMs;

// ------------------------------------------------------------------ time parsing

bool digits(const std::string& s, std::size_t pos, std::size_t count, int& out) {
  if (pos + count > s.size()) return false;
  int value = 0;
  for (std::size_t i = pos; i < pos + count; ++i) {
    if (s[i] < '0' || s[i] > '9') return false;
    value = value * 10 + (s[i] - '0');
  }
  out = value;
  return true;
}

// Days since 1970-01-01 of a proleptic Gregorian date (Howard Hinnant's algorithm).
int64_t days_from_civil(int64_t y, unsigned m, unsigned d) {
  y -= m <= 2 ? 1 : 0;
  const int64_t era = (y >= 0 ? y : y - 399) / 400;
  const unsigned yoe = static_cast<unsigned>(y - era * 400);
  const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return era * 146097 + static_cast<int64_t>(doe) - 719468;
}

bool leap(int y) { return (y % 4 == 0 && y % 100 != 0) || y % 400 == 0; }

int days_in_month(int y, int m) {
  static constexpr int kDays[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
  return m == 2 && leap(y) ? 29 : kDays[m - 1];
}

// ------------------------------------------------------------------ JSON helpers

std::string str_field(const JsonObject& row, const char* key) {
  auto it = row.find(key);
  return it == row.end() ? std::string() : it->second.as_string("");
}

int64_t int_field(const JsonObject& row, const char* key) {
  auto it = row.find(key);
  return it == row.end() ? 0 : it->second.as_int(0);
}

double num_field(const JsonObject& row, const char* key) {
  auto it = row.find(key);
  return it == row.end() ? 0.0 : it->second.as_double(0.0);
}

bool bool_field(const JsonObject& row, const char* key) {
  auto it = row.find(key);
  return it != row.end() && it->second.as_bool(false);
}

bool parse_array(const std::string& json, const char* what, JsonValue& root, std::string* error) {
  std::string parse_error;
  if (!json_util::json_parse(json, root, &parse_error)) {
    if (error) *error = std::string(what) + " reply is not JSON: " + parse_error;
    return false;
  }
  if (!root.is_array()) {
    if (error) *error = std::string(what) + " reply is not a JSON array";
    return false;
  }
  return true;
}

template <typename Row, typename Read>
bool parse_rows(const std::string& json, const char* what, std::vector<Row>& out, std::string* error,
                Read read) {
  JsonValue root;
  if (!parse_array(json, what, root, error)) return false;
  out.clear();
  for (const JsonValue& item : *root.as_array()) {
    if (const JsonObject* row = item.as_object()) out.push_back(read(*row));
  }
  return true;
}

// ------------------------------------------------------------------ graph helpers

template <typename Row>
const Row* latest(const std::vector<const Row*>& rows) {
  const Row* best = nullptr;
  int64_t best_at = 0;
  for (const Row* row : rows) {
    const int64_t at = parse_hub_time(row->created_at).value_or(0);
    if (!best || at > best_at) {
      best = row;
      best_at = at;
    }
  }
  return best;
}

// countFields: a count shown as a floor ("≥ n unit", estimated) when its list is partial.
void count_fields(Mark& mark, std::size_t count, const std::string& unit, bool floor) {
  mark.value = static_cast<double>(count);
  mark.unit = unit;
  if (floor) {
    mark.provenance = Provenance::kEstimated;
    mark.display = std::string(kAtLeast) + format_grouped(static_cast<int64_t>(count)) + " " + unit;
  } else {
    mark.provenance = Provenance::kMeasured;
  }
}

// ------------------------------------------------------------------ vector math

Vec3 sub(const Vec3& a, const Vec3& b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
double dot(const Vec3& a, const Vec3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
Vec3 cross(const Vec3& a, const Vec3& b) {
  return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
Vec3 normalize(const Vec3& v) {
  const double len = std::sqrt(dot(v, v));
  return len > 0.0 ? Vec3{v.x / len, v.y / len, v.z / len} : Vec3{};
}

// three.js Object3D.rotation.y applied to a point.
Vec3 rotate_y(const Vec3& p, double angle) {
  const double c = std::cos(angle);
  const double s = std::sin(angle);
  return {p.x * c + p.z * s, p.y, -p.x * s + p.z * c};
}

}  // namespace

// ==================================================================== time windows

std::vector<WindowPreset> window_presets() {
  return {WindowPreset::k1h, WindowPreset::k24h, WindowPreset::k7d, WindowPreset::k30d,
          WindowPreset::kAll};
}

std::string window_id(WindowPreset preset) {
  switch (preset) {
    case WindowPreset::k1h: return "1h";
    case WindowPreset::k24h: return "24h";
    case WindowPreset::k7d: return "7d";
    case WindowPreset::k30d: return "30d";
    case WindowPreset::kAll: return "all";
  }
  return "24h";
}

std::optional<WindowPreset> parse_window(const std::string& id) {
  for (WindowPreset preset : window_presets()) {
    if (window_id(preset) == id) return preset;
  }
  return std::nullopt;
}

std::string hub_window_label(WindowPreset preset) {
  return preset == WindowPreset::kAll ? "all time" : "last " + window_id(preset);
}

std::optional<int64_t> window_since_ms(WindowPreset preset, int64_t now_ms) {
  switch (preset) {
    case WindowPreset::k1h: return now_ms - kHourMs;
    case WindowPreset::k24h: return now_ms - kDayMs;
    case WindowPreset::k7d: return now_ms - 7 * kDayMs;
    case WindowPreset::k30d: return now_ms - 30 * kDayMs;
    case WindowPreset::kAll: return std::nullopt;
  }
  return std::nullopt;
}

std::optional<int64_t> parse_hub_time(const std::string& value) {
  // YYYY-MM-DD[THH:MM[:SS[.fff...]][Z|±HH:MM]]
  int year = 0, month = 0, day = 0;
  if (value.size() < 10 || !digits(value, 0, 4, year) || value[4] != '-' ||
      !digits(value, 5, 2, month) || value[7] != '-' || !digits(value, 8, 2, day)) {
    return std::nullopt;
  }
  if (month < 1 || month > 12 || day < 1 || day > days_in_month(year, month)) return std::nullopt;
  int64_t ms = days_from_civil(year, static_cast<unsigned>(month), static_cast<unsigned>(day)) * kDayMs;
  std::size_t pos = 10;
  if (pos == value.size()) return ms;  // a date alone is UTC midnight
  if (value[pos] != 'T' && value[pos] != 't') return std::nullopt;
  ++pos;
  int hour = 0, minute = 0, second = 0;
  if (!digits(value, pos, 2, hour) || pos + 2 >= value.size() || value[pos + 2] != ':' ||
      !digits(value, pos + 3, 2, minute)) {
    return std::nullopt;
  }
  pos += 5;
  if (pos < value.size() && value[pos] == ':') {
    if (!digits(value, pos + 1, 2, second)) return std::nullopt;
    pos += 3;
  }
  if (hour > 23 || minute > 59 || second > 59) return std::nullopt;
  int millis = 0;
  if (pos < value.size() && value[pos] == '.') {
    ++pos;
    const std::size_t start = pos;
    while (pos < value.size() && value[pos] >= '0' && value[pos] <= '9') {
      if (pos - start < 3) millis = millis * 10 + (value[pos] - '0');
      ++pos;
    }
    if (pos == start) return std::nullopt;
    for (std::size_t n = pos - start; n < 3; ++n) millis *= 10;  // ".5" is 500 ms
  }
  int64_t offset_minutes = 0;
  if (pos < value.size()) {
    const char sign = value[pos];
    if (sign == 'Z' || sign == 'z') {
      ++pos;
    } else if (sign == '+' || sign == '-') {
      int oh = 0, om = 0;
      if (!digits(value, pos + 1, 2, oh) || pos + 3 >= value.size() || value[pos + 3] != ':' ||
          !digits(value, pos + 4, 2, om) || oh > 23 || om > 59) {
        return std::nullopt;
      }
      offset_minutes = (sign == '+' ? 1 : -1) * (oh * 60 + om);
      pos += 6;
    } else {
      return std::nullopt;
    }
  }
  if (pos != value.size()) return std::nullopt;
  ms += (static_cast<int64_t>(hour) * 3600 + minute * 60 + second) * 1000 + millis;
  return ms - offset_minutes * 60 * 1000;
}

bool in_hub_window(const std::string& value, WindowPreset preset, int64_t now_ms) {
  const auto ms = parse_hub_time(value);
  if (!ms) return false;
  const auto since = window_since_ms(preset, now_ms);
  return (!since || *ms >= *since) && *ms <= now_ms;
}

// ==================================================================== data

bool parse_agents(const std::string& json, std::vector<Agent>& out, std::string* error) {
  return parse_rows(json, "/ca/agents", out, error, [](const JsonObject& row) {
    return Agent{str_field(row, "id"), str_field(row, "display_name")};
  });
}

bool parse_metrics(const std::string& json, std::vector<Metric>& out, std::string* error) {
  return parse_rows(json, "/ca/metrics", out, error, [](const JsonObject& row) {
    Metric m;
    m.agent_id = str_field(row, "agent_id");
    m.lines_written = int_field(row, "lines_written");
    m.tokens_used = int_field(row, "tokens_used");
    m.tokens_cached = int_field(row, "tokens_cached");
    m.provider_calls = int_field(row, "provider_calls");
    return m;
  });
}

bool parse_budget(const std::string& json, std::optional<Budget>& out, std::string* error) {
  JsonValue root;
  std::string parse_error;
  out.reset();
  if (!json_util::json_parse(json, root, &parse_error)) {
    if (error) *error = "/ca/budget reply is not JSON: " + parse_error;
    return false;
  }
  if (root.is_null()) return true;
  const JsonObject* row = root.as_object();
  if (!row) {
    if (error) *error = "/ca/budget reply is not an object or null";
    return false;
  }
  Budget b;
  b.agent_id = str_field(*row, "agent_id");
  b.limit_units = num_field(*row, "limit_units");
  b.spent_units = num_field(*row, "spent_units");
  b.paused = bool_field(*row, "paused");
  out = b;
  return true;
}

bool parse_messages(const std::string& json, std::vector<Message>& out, std::string* error) {
  return parse_rows(json, "/ca/messages", out, error, [](const JsonObject& row) {
    Message m;
    m.id = str_field(row, "id");
    m.from_agent = str_field(row, "from_agent");
    m.to_agent = str_field(row, "to_agent");
    m.kind = str_field(row, "kind");
    m.status = str_field(row, "status");
    m.created_at = str_field(row, "created_at");
    m.body = str_field(row, "body");
    return m;
  });
}

bool parse_wakes(const std::string& json, std::vector<Wake>& out, std::string* error) {
  return parse_rows(json, "/ca/wakes", out, error, [](const JsonObject& row) {
    Wake w;
    w.id = str_field(row, "id");
    w.target_agent = str_field(row, "target_agent");
    w.status = str_field(row, "status");
    w.created_at = str_field(row, "created_at");
    return w;
  });
}

std::string budget_path(const std::string& agent_id) {
  return "/ca/budget?agent=" + json_util::url_encode(agent_id);
}

// ==================================================================== coverage

ListCoverage list_coverage(const std::vector<std::string>& created_at, std::size_t limit,
                           WindowPreset preset, int64_t now_ms) {
  if (created_at.size() < limit) return {std::nullopt, false};
  int64_t start = kNoCoverage;
  for (const std::string& at : created_at) {
    if (const auto ms = parse_hub_time(at); ms && *ms < start) start = *ms;
  }
  const auto since = window_since_ms(preset, now_ms);
  return {start, !since || *since < start};
}

Coverage topology_coverage(const std::vector<Message>& messages, const std::vector<Wake>& wakes,
                           WindowPreset preset, int64_t now_ms) {
  std::vector<std::string> m_at, w_at;
  for (const Message& m : messages) m_at.push_back(m.created_at);
  for (const Wake& w : wakes) w_at.push_back(w.created_at);
  const ListCoverage m = list_coverage(m_at, kMessageListLimit, preset, now_ms);
  const ListCoverage w = list_coverage(w_at, kWakeListLimit, preset, now_ms);
  return {m.partial, w.partial, m.coverage_start, w.coverage_start};
}

bool any_partial(const Coverage& coverage) {
  return coverage.messages_partial || coverage.wakes_partial;
}

std::optional<std::string> partial_lists_label(const Coverage& coverage) {
  if (coverage.messages_partial && coverage.wakes_partial) return "messages and wakes";
  if (coverage.messages_partial) return "messages";
  if (coverage.wakes_partial) return "wakes";
  return std::nullopt;
}

bool is_goal_message(const Message& message) {
  return message.body.rfind(kGoalBodyPrefix, 0) == 0;
}

TopologyData filter_topology_data(const TopologyData& data, const std::optional<std::string>& agent_id,
                                  bool keep_peers) {
  if (!agent_id) return data;
  TopologyData out;
  std::set<std::string> keep{*agent_id};
  for (const Message& m : data.messages) {
    if (m.from_agent != *agent_id && m.to_agent != *agent_id) continue;
    out.messages.push_back(m);
    if (keep_peers) {
      keep.insert(m.from_agent);
      keep.insert(m.to_agent);
    }
  }
  for (const Agent& a : data.agents)
    if (keep.count(a.id)) out.agents.push_back(a);
  for (const Metric& m : data.metrics)
    if (keep.count(m.agent_id)) out.metrics.push_back(m);
  for (const Budget& b : data.budgets)
    if (keep.count(b.agent_id)) out.budgets.push_back(b);
  for (const Wake& w : data.wakes)
    if (keep.count(w.target_agent)) out.wakes.push_back(w);
  return out;
}

// ==================================================================== graph

std::string provenance_name(Provenance provenance) {
  switch (provenance) {
    case Provenance::kMeasured: return "measured";
    case Provenance::kEstimated: return "estimated";
    case Provenance::kUnknown: return "unknown";
  }
  return "unknown";
}

Constellation build_constellation(const TopologyData& data, WindowPreset preset, int64_t now_ms,
                                  const Coverage& coverage) {
  Constellation graph;
  if (data.agents.empty()) return graph;
  const std::string window_label = hub_window_label(preset);
  std::set<std::string> ids;
  for (const Agent& a : data.agents) ids.insert(a.id);

  std::vector<const Message*> win_messages;
  std::vector<const Wake*> win_wakes;
  std::set<std::string> active_ids;
  for (const Message& m : data.messages) {
    if (!in_hub_window(m.created_at, preset, now_ms)) continue;
    win_messages.push_back(&m);
    active_ids.insert(m.from_agent);
    active_ids.insert(m.to_agent);
  }
  for (const Wake& w : data.wakes) {
    if (!in_hub_window(w.created_at, preset, now_ms)) continue;
    win_wakes.push_back(&w);
    active_ids.insert(w.target_agent);
  }

  GraphNode hub;
  hub.id = "hub";
  hub.label = "Hub";
  hub.role = "Shared Hub";
  hub.tier = 0;
  hub.tone = Tone::kOk;
  hub.metric = std::to_string(data.agents.size()) + " agents";
  hub.metric_label = "Roster";
  hub.mark.kind = "hub";
  hub.mark.id = "hub";
  hub.mark.label = "Agents";
  hub.mark.value = static_cast<double>(data.agents.size());
  hub.mark.unit = "agents";
  hub.mark.bucket = "current roster";
  hub.mark.provenance = Provenance::kMeasured;
  graph.nodes.push_back(hub);

  const bool partial = any_partial(coverage);
  const double count = static_cast<double>(std::max<std::size_t>(1, data.agents.size()));
  for (std::size_t idx = 0; idx < data.agents.size(); ++idx) {
    const Agent& agent = data.agents[idx];
    const Metric* metric = nullptr;
    for (const Metric& m : data.metrics)
      if (m.agent_id == agent.id) { metric = &m; break; }
    const Budget* budget = nullptr;
    for (const Budget& b : data.budgets)
      if (b.agent_id == agent.id) { budget = &b; break; }

    GraphNode node;
    node.id = agent.id;
    node.label = agent.display_name;
    node.tier = 1;
    node.angle = static_cast<double>(idx) * 360.0 / count;
    if (budget && budget->paused) {
      node.role = "Paused by budget";
      node.tone = Tone::kCrit;
    } else if (active_ids.count(agent.id)) {
      node.role = "Active (" + window_label + ")";
      node.tone = Tone::kCyan;
    } else if (partial) {
      node.role = "No loaded events (" + window_label + "; older rows not loaded)";
      node.tone = Tone::kUnknown;
    } else {
      node.role = "Quiet (" + window_label + ")";
      node.tone = Tone::kIdle;
    }
    node.metric = metric ? format_grouped(metric->provider_calls) + " calls" : kEmDash;
    node.metric_label = "Provider calls";
    node.data = {
        {"Lines written", metric ? format_grouped(metric->lines_written) : kEmDash},
        {"Tokens (est.)", metric ? format_grouped(metric->tokens_used) : kEmDash},
        {"Budget", budget ? js_number(budget->spent_units) + "/" + js_number(budget->limit_units)
                          : kEmDash},
    };
    node.mark.kind = "agent";
    node.mark.id = agent.id;
    node.mark.label = "Provider calls";
    if (metric) node.mark.value = static_cast<double>(metric->provider_calls);
    node.mark.unit = "calls";
    node.mark.bucket = kLifetimeBucket;
    node.mark.provenance = metric ? Provenance::kMeasured : Provenance::kUnknown;
    node.mark.agent_id = agent.id;
    node.mark.target_kind = "agent";
    node.mark.target_id = agent.id;
    graph.nodes.push_back(std::move(node));
  }

  // One edge per sender->recipient pair and type, in first-seen order; goal sends get
  // their own edge, not a message edge.
  std::vector<std::tuple<bool, std::string, std::string>> pair_keys;
  std::map<std::tuple<bool, std::string, std::string>, std::vector<const Message*>> pairs;
  for (const Message* m : win_messages) {
    if (m->from_agent == m->to_agent || !ids.count(m->from_agent) || !ids.count(m->to_agent)) continue;
    auto key = std::make_tuple(is_goal_message(*m), m->from_agent, m->to_agent);
    auto [it, inserted] = pairs.try_emplace(key);
    if (inserted) pair_keys.push_back(key);
    it->second.push_back(m);
  }
  for (const auto& key : pair_keys) {
    const auto& rows = pairs[key];
    const auto& [goal, from, to] = key;
    const Message* last = latest(rows);
    GraphEdge edge;
    edge.id = std::string(goal ? "goal" : "msg") + ":" + from + "->" + to;
    edge.source = from;
    edge.target = to;
    edge.label = std::string(goal ? "Goals " : "Messages ") + from + " " + kArrow + " " + to;
    edge.active = std::any_of(rows.begin(), rows.end(), [](const Message* r) { return r->status == "pending"; });
    edge.mark.kind = "message";
    edge.mark.id = edge.id;
    edge.mark.label = goal ? "Goals" : "Messages";
    count_fields(edge.mark, rows.size(), goal ? "goals" : "messages", coverage.messages_partial);
    edge.mark.bucket = window_label;
    edge.mark.agent_id = from;
    if (last && !last->id.empty()) {
      edge.mark.target_kind = "message";
      edge.mark.target_id = last->id;
    }
    graph.edges.push_back(std::move(edge));
  }

  // A wake-tagged send is both a kind=wake message row and a wake request, so it draws
  // a msg: and a wake: edge.
  std::vector<std::string> wake_targets;
  std::map<std::string, std::vector<const Wake*>> wakes_by_target;
  for (const Wake* w : win_wakes) {
    if (!ids.count(w->target_agent)) continue;
    auto [it, inserted] = wakes_by_target.try_emplace(w->target_agent);
    if (inserted) wake_targets.push_back(w->target_agent);
    it->second.push_back(w);
  }
  for (const std::string& to : wake_targets) {
    const auto& rows = wakes_by_target[to];
    const Wake* last = latest(rows);
    GraphEdge edge;
    edge.id = "wake:" + to;
    edge.source = "hub";
    edge.target = to;
    edge.label = std::string("Hub wakes ") + kArrow + " " + to;
    edge.active = std::any_of(rows.begin(), rows.end(), [](const Wake* r) { return r->status == "pending"; });
    edge.mark.kind = "wake";
    edge.mark.id = edge.id;
    edge.mark.label = "Wakes";
    count_fields(edge.mark, rows.size(), "wakes", coverage.wakes_partial);
    edge.mark.bucket = window_label;
    edge.mark.agent_id = to;
    if (last && !last->id.empty()) {
      edge.mark.target_kind = "wake";
      edge.mark.target_id = last->id;
    }
    graph.edges.push_back(std::move(edge));
  }
  return graph;
}

std::string format_grouped(int64_t value) {
  const bool negative = value < 0;
  // Through unsigned so INT64_MIN does not overflow.
  uint64_t magnitude = negative ? 0 - static_cast<uint64_t>(value) : static_cast<uint64_t>(value);
  std::string digits_text = std::to_string(magnitude);
  std::string out;
  const std::size_t n = digits_text.size();
  for (std::size_t i = 0; i < n; ++i) {
    if (i > 0 && (n - i) % 3 == 0) out.push_back(',');
    out.push_back(digits_text[i]);
  }
  return negative ? "-" + out : out;
}

std::string format_number(double value, int max_fraction_digits) {
  if (!std::isfinite(value)) return kEmDash;
  const double scale = std::pow(10.0, max_fraction_digits);
  const double rounded = std::round(std::fabs(value) * scale);  // half away from zero
  const auto whole = static_cast<int64_t>(std::floor(rounded / scale));
  auto frac = static_cast<int64_t>(rounded - static_cast<double>(whole) * scale);
  std::string out = format_grouped(whole);
  if (frac > 0) {
    std::string frac_text = std::to_string(frac);
    while (static_cast<int>(frac_text.size()) < max_fraction_digits) frac_text.insert(0, "0");
    while (!frac_text.empty() && frac_text.back() == '0') frac_text.pop_back();
    out += "." + frac_text;
  }
  return value < 0 && (whole != 0 || frac != 0) ? "-" + out : out;
}

std::string js_number(double value) {
  if (std::isnan(value)) return "NaN";
  if (std::isinf(value)) return value > 0 ? "Infinity" : "-Infinity";
  if (value == std::floor(value) && std::fabs(value) < 1e21) {
    char buf[32];
    std::snprintf(buf, sizeof buf, "%.0f", value);
    return std::string(buf) == "-0" ? "0" : buf;
  }
  char buf[64];
  const auto result = std::to_chars(buf, buf + sizeof buf, value);
  return std::string(buf, result.ptr);
}

std::string format_mark_value(const Mark& mark) {
  if (!mark.value || !std::isfinite(*mark.value) || mark.provenance == Provenance::kUnknown) {
    return kEmDash;
  }
  if (!mark.display.empty()) return mark.display;
  const std::string num = format_number(*mark.value, 1);
  return mark.unit.empty() ? num : num + " " + mark.unit;
}

std::string mark_readout(const Mark& mark) {
  return mark.label + ": " + format_mark_value(mark) + kMiddleDot + mark.bucket + kMiddleDot +
         provenance_name(mark.provenance);
}

// ==================================================================== 3D scene

Scene collaboration_scene(const Constellation& graph) {
  Scene scene;
  std::size_t satellites = 0;
  for (const GraphNode& n : graph.nodes)
    if (n.tier != 0) ++satellites;
  std::map<std::string, Vec3> positions;
  for (std::size_t index = 0; index < graph.nodes.size(); ++index) {
    const GraphNode& node = graph.nodes[index];
    Vec3 position;
    if (node.tier != 0) {
      const double degrees = node.angle ? *node.angle
                                        : static_cast<double>(index) * 360.0 /
                                              static_cast<double>(std::max<std::size_t>(1, satellites));
      const double radians = degrees * kPi / 180.0;
      position = {std::cos(radians) * kRingRadius, 0.0, std::sin(radians) * kRingRadius};
    }
    positions[node.id] = position;
    ScenePoint point;
    point.id = node.id;
    point.label = node.label;
    point.position = position;
    point.radius = node.tier == 0 ? kHubRadius : kAgentRadius;
    point.tone = node.tone;
    point.hub = node.tier == 0;
    scene.nodes.push_back(std::move(point));
  }
  for (const GraphEdge& edge : graph.edges) {
    auto from = positions.find(edge.source);
    auto to = positions.find(edge.target);
    if (from == positions.end() || to == positions.end()) continue;
    scene.links.push_back({edge.id, edge.source, edge.target, from->second, to->second, edge.active});
  }
  return scene;
}

TopologyView build_view(const TopologyData& all, WindowPreset preset, int64_t now_ms,
                        const std::optional<std::string>& agent_filter) {
  TopologyView view;
  view.coverage = topology_coverage(all.messages, all.wakes, preset, now_ms);
  const TopologyData data = filter_topology_data(all, agent_filter, true);
  view.graph = build_constellation(data, preset, now_ms, view.coverage);
  view.scene = collaboration_scene(view.graph);
  view.empty_roster = all.agents.empty();
  view.subtitle = std::string("Agents, messages, goals, and Hub wakes") + kMiddleDot + hub_window_label(preset);
  if (const auto lists = partial_lists_label(view.coverage)) {
    view.subtitle += std::string(kMiddleDot) + "only the newest " + *lists + " are loaded";
  }
  for (const GraphNode& n : view.graph.nodes) view.marks.push_back(n.mark);
  for (const GraphEdge& e : view.graph.edges) view.marks.push_back(e.mark);
  return view;
}

const char* tone_hex(const ThemePalette& palette, Tone tone) {
  switch (tone) {
    case Tone::kOk: return palette.ok;
    case Tone::kWarn: return palette.warn;
    case Tone::kCrit: return palette.error;
    case Tone::kCyan: return palette.info;
    case Tone::kIdle:
    case Tone::kUnknown: return palette.text_muted;
  }
  return palette.text_muted;
}

const char* link_hex(const ThemePalette& palette, bool active) {
  return active ? palette.info : palette.text_muted;
}

// ==================================================================== camera

Camera default_camera() {
  Camera camera;
  camera.yaw = 0.0;
  camera.pitch = std::atan2(3.4, 6.8);
  camera.distance = std::hypot(3.4, 6.8);
  return camera;
}

Vec3 camera_position(const Camera& camera) {
  return {0.0, camera.distance * std::sin(camera.pitch), camera.distance * std::cos(camera.pitch)};
}

Camera orbit_step(Camera camera, double radians) {
  camera.yaw = std::remainder(camera.yaw + radians, 2.0 * kPi);
  return camera;
}

Camera drag_camera(Camera camera, double dx_px, double dy_px) {
  camera = orbit_step(camera, dx_px * kDragRadiansPerPixel);
  camera.pitch = std::clamp(camera.pitch + dy_px * kDragRadiansPerPixel, kMinPitch, kMaxPitch);
  return camera;
}

Camera zoom_camera(Camera camera, double wheel_steps) {
  const double far_limit = std::max(kMaxDistance, std::min(camera.distance, kMaxFitDistance));
  camera.distance = std::clamp(camera.distance * std::pow(0.9, wheel_steps), kMinDistance, far_limit);
  return camera;
}

Camera fit_camera(const Camera& camera, double width, double height, double fill) {
  Camera c = camera;
  c.shift_y = 0.0;
  if (width <= 0.0 || height <= 0.0) {
    c.distance = std::clamp(c.distance, kMinDistance, kMaxDistance);
    return c;
  }
  // Points that bound the scene at any yaw: the ring widened by an agent's radius, at a
  // sphere's top and bottom, plus the Hub's top and bottom.
  std::vector<Vec3> bounds;
  const double r = kRingRadius + kAgentRadius;
  for (int s = 0; s < 72; ++s) {
    const double t = 2.0 * kPi * s / 72.0;
    for (double y : {-kAgentRadius, kAgentRadius}) bounds.push_back({std::cos(t) * r, y, std::sin(t) * r});
  }
  bounds.push_back({0.0, kHubRadius, 0.0});
  bounds.push_back({0.0, -kHubRadius, 0.0});
  // At `distance`: whether the bounds fit once centred, and the shift that centres them.
  auto measure = [&](double distance, double* shift) {
    Camera probe = c;
    probe.yaw = 0.0;
    probe.distance = distance;
    double x0 = width, x1 = 0.0, y0 = height, y1 = 0.0;
    for (const Vec3& p : bounds) {
      const Projected q = project(probe, p, width, height);
      if (!q.visible) return false;
      x0 = std::min(x0, q.x);
      x1 = std::max(x1, q.x);
      y0 = std::min(y0, q.y);
      y1 = std::max(y1, q.y);
    }
    if (shift) *shift = (height / 2.0 - (y0 + y1) / 2.0) / height;
    const double mx = width * (1.0 - fill) / 2.0;
    return x0 >= mx && x1 <= width - mx && (y1 - y0) <= height * fill;
  };
  double lo = kMinDistance;
  double hi = kMaxDistance;
  // A tall, narrow canvas needs more than the zoom limit: widen the search to the far one.
  if (!measure(hi, nullptr)) hi = kMaxFitDistance;
  if (measure(lo, nullptr)) {
    hi = lo;
  } else if (measure(hi, nullptr)) {
    for (int i = 0; i < 40; ++i) {
      const double mid = (lo + hi) / 2.0;
      (measure(mid, nullptr) ? hi : lo) = mid;
    }
  }
  c.distance = hi;
  measure(hi, &c.shift_y);
  return c;
}

bool orbit_loop_allowed(bool orbit, bool visible, bool reduced_motion) {
  return orbit && visible && !reduced_motion;
}

Projected project(const Camera& camera, const Vec3& p, double width, double height) {
  Projected out;
  const Vec3 eye = camera_position(camera);
  const Vec3 forward = normalize(sub(Vec3{}, eye));
  const Vec3 right = normalize(cross(forward, Vec3{0.0, 1.0, 0.0}));
  const Vec3 up = cross(right, forward);
  const Vec3 v = sub(rotate_y(p, camera.yaw), eye);
  out.depth = dot(v, forward);
  out.visible = out.depth >= kNear && out.depth <= kFar && width > 0.0 && height > 0.0;
  if (out.depth <= 0.0 || height <= 0.0) return out;
  const double focal = (height / 2.0) / std::tan(camera.fov_degrees * kPi / 360.0);
  out.scale = focal / out.depth;
  out.x = width / 2.0 + dot(v, right) * out.scale;
  out.y = height / 2.0 - dot(v, up) * out.scale + camera.shift_y * height;
  return out;
}

Frame project_scene(const Scene& scene, const Camera& camera, double width, double height,
                    int ring_segments) {
  Frame frame;
  frame.width = width;
  frame.height = height;
  for (std::size_t i = 0; i < scene.nodes.size(); ++i) {
    const Projected c = project(camera, scene.nodes[i].position, width, height);
    if (!c.visible) continue;
    frame.nodes.push_back({i, c, scene.nodes[i].radius * c.scale});
  }
  for (std::size_t i = 0; i < scene.links.size(); ++i) {
    const Projected a = project(camera, scene.links[i].from, width, height);
    const Projected b = project(camera, scene.links[i].to, width, height);
    if (!a.visible || !b.visible) continue;
    frame.links.push_back({i, a, b});
  }
  if (!scene.nodes.empty() && ring_segments >= 3) {
    for (int s = 0; s <= ring_segments; ++s) {
      const double t = 2.0 * kPi * static_cast<double>(s) / static_cast<double>(ring_segments);
      frame.ring.push_back(project(camera, {std::cos(t) * kRingRadius, 0.0, std::sin(t) * kRingRadius},
                                   width, height));
    }
  }
  for (std::size_t i = 0; i < frame.links.size(); ++i) {
    frame.draw_order.push_back({DrawKind::kLink, i, (frame.links[i].from.depth + frame.links[i].to.depth) / 2.0});
  }
  for (std::size_t i = 0; i < frame.nodes.size(); ++i) {
    frame.draw_order.push_back({DrawKind::kNode, i, frame.nodes[i].center.depth});
  }
  // Far to near; at equal depth a link goes under a node.
  std::stable_sort(frame.draw_order.begin(), frame.draw_order.end(), [](const DrawItem& a, const DrawItem& b) {
    if (a.depth != b.depth) return a.depth > b.depth;
    return a.kind == DrawKind::kLink && b.kind == DrawKind::kNode;
  });
  return frame;
}

std::optional<Pick> pick_at(const Scene& scene, const Frame& frame, double x, double y) {
  std::optional<Pick> best;
  double best_depth = 0.0;
  auto offer = [&](DrawKind kind, const std::string& id, double depth) {
    if (!best || depth < best_depth) {
      best = Pick{kind, id};
      best_depth = depth;
    }
  };
  for (const FrameNode& n : frame.nodes) {
    const double d = std::hypot(x - n.center.x, y - n.center.y);
    if (d <= std::max(n.radius_px, 3.0)) {
      // Depth of the sphere's surface under the cursor, nearer than its centre.
      const double r = scene.nodes[n.index].radius;
      const double off = n.radius_px > 0.0 ? std::min(1.0, d / n.radius_px) : 0.0;
      offer(DrawKind::kNode, scene.nodes[n.index].id, n.center.depth - r * std::sqrt(1.0 - off * off));
    }
  }
  for (const FrameLink& l : frame.links) {
    const double dx = l.to.x - l.from.x;
    const double dy = l.to.y - l.from.y;
    const double len2 = dx * dx + dy * dy;
    double t = len2 > 0.0 ? ((x - l.from.x) * dx + (y - l.from.y) * dy) / len2 : 0.0;
    t = std::clamp(t, 0.0, 1.0);
    const double px = l.from.x + t * dx;
    const double py = l.from.y + t * dy;
    const double scale = l.from.scale + t * (l.to.scale - l.from.scale);
    if (std::hypot(x - px, y - py) <= std::max(kLinePickThreshold * scale, 2.0)) {
      offer(DrawKind::kLink, scene.links[l.index].id, l.from.depth + t * (l.to.depth - l.from.depth));
    }
  }
  return best;
}

const Mark* mark_for(const Constellation& graph, const Pick& pick) {
  if (pick.kind == DrawKind::kNode) {
    for (const GraphNode& n : graph.nodes)
      if (n.id == pick.id) return &n.mark;
  } else {
    for (const GraphEdge& e : graph.edges)
      if (e.id == pick.id) return &e.mark;
  }
  return nullptr;
}

namespace {

// Distance from (px, py) to the nearest point of `box` (0 inside it).
double box_distance(const LabelBox& box, double px, double py) {
  const double dx = std::max({box.x - px, 0.0, px - (box.x + box.width)});
  const double dy = std::max({box.y - py, 0.0, py - (box.y + box.height)});
  return std::hypot(dx, dy);
}

bool boxes_overlap(const LabelBox& a, const LabelBox& b) {
  return a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
}

}  // namespace

std::vector<std::optional<LabelBox>> place_labels(const Scene& scene, const Frame& frame,
                                                  const std::vector<LabelSize>& sizes) {
  const std::size_t count = frame.nodes.size();
  std::vector<std::optional<LabelBox>> out(count);
  if (sizes.size() != count) return out;
  constexpr double kGap = 3.0;
  auto radius_of = [&](std::size_t i) { return std::max(3.0, frame.nodes[i].radius_px); };

  std::optional<Projected> hub;
  for (const FrameNode& fn : frame.nodes)
    if (scene.nodes[fn.index].hub) hub = fn.center;

  std::vector<std::size_t> order(count);
  for (std::size_t i = 0; i < count; ++i) order[i] = i;
  std::stable_sort(order.begin(), order.end(), [&](std::size_t a, std::size_t b) {
    const bool a_hub = scene.nodes[frame.nodes[a].index].hub;
    const bool b_hub = scene.nodes[frame.nodes[b].index].hub;
    if (a_hub != b_hub) return a_hub;
    return frame.nodes[a].center.depth < frame.nodes[b].center.depth;
  });

  std::vector<LabelBox> taken;
  auto fits = [&](const LabelBox& box, std::size_t own) {
    if (box.x < 1 || box.y < 1 || box.x + box.width > frame.width - 1 || box.y + box.height > frame.height - 1)
      return false;
    for (const LabelBox& t : taken)
      if (boxes_overlap(t, box)) return false;
    const FrameNode& mine = frame.nodes[own];
    const double own_gap = box_distance(box, mine.center.x, mine.center.y) - radius_of(own);
    for (std::size_t j = 0; j < count; ++j) {
      if (j == own) continue;
      const FrameNode& other = frame.nodes[j];
      const double gap = box_distance(box, other.center.x, other.center.y) - radius_of(j);
      if (gap < std::max(0.0, own_gap) + kLabelClearance) return false;
    }
    return true;
  };

  for (const std::size_t i : order) {
    const FrameNode& fn = frame.nodes[i];
    const LabelSize& size = sizes[i];
    const double w = size.width;
    const double h = size.height;
    const double cx = fn.center.x;
    const double cy = fn.center.y;
    const double r = radius_of(i);
    std::vector<LabelBox> spots;
    if (hub && !scene.nodes[fn.index].hub) {
      const double dx = cx - hub->x;
      const double dy = cy - hub->y;
      const double len = std::hypot(dx, dy);
      if (len > 1e-6) {
        const double ux = dx / len;
        const double uy = dy / len;
        // Push the box's centre out until its edge clears the sphere by kGap.
        const double reach = r + kGap + std::abs(ux) * w / 2 + std::abs(uy) * h / 2;
        spots.push_back({cx + ux * reach - w / 2, cy + uy * reach - h / 2, w, h});
      }
    }
    spots.push_back({cx - w / 2, cy + r + kGap, w, h});
    spots.push_back({cx - w / 2, cy - r - kGap - h, w, h});
    spots.push_back({cx + r + kGap + 1, cy - h / 2, w, h});
    spots.push_back({cx - r - kGap - 1 - w, cy - h / 2, w, h});

    std::optional<LabelBox> chosen;
    for (const LabelBox& spot : spots) {
      if (fits(spot, i)) {
        chosen = spot;
        break;
      }
    }
    if (!chosen && size.must) {
      LabelBox spot = spots.front();
      spot.x = std::clamp(spot.x, 2.0, std::max(2.0, frame.width - w - 2.0));
      spot.y = std::clamp(spot.y, 2.0, std::max(2.0, frame.height - h - 2.0));
      chosen = spot;
    }
    if (!chosen) continue;
    taken.push_back(*chosen);
    out[i] = chosen;
  }
  return out;
}

}  // namespace rp::dashboard::ca_topology
