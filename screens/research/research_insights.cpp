#include "research_insights.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <map>
#include <regex>
#include <set>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::research {

namespace jl = rp::dashboard::json_lite;

namespace {

std::string lower(std::string_view s) {
  std::string out(s);
  std::transform(out.begin(), out.end(), out.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return out;
}

std::string trim(std::string_view s) {
  size_t b = 0;
  size_t e = s.size();
  while (b < e && std::isspace(static_cast<unsigned char>(s[b]))) ++b;
  while (e > b && std::isspace(static_cast<unsigned char>(s[e - 1]))) --e;
  return std::string(s.substr(b, e - b));
}

std::string str_of(const jl::Value& obj, std::string_view key) {
  const auto* v = obj.find(key);
  return v && v->is_string() ? v->str_val : std::string();
}

SplitScore parse_split(const jl::Value* v) {
  SplitScore s;
  if (!v || !v->is_object()) return s;
  const auto* value = v->find("value");
  if (!value || !value->is_number()) return s;
  s.present = true;
  s.value = value->double_val;
  if (const auto* d = v->find("delta"); d && d->is_number()) s.delta = d->double_val;
  s.delta_from = str_of(*v, "delta_from");
  return s;
}

SlotInfo slot_of(const jl::Value* v) {
  SlotInfo s;
  if (!v || !v->is_object()) return s;
  if (const auto* i = v->find("index"); i && i->is_number()) s.index = static_cast<int>(i->int_val);
  s.url = str_of(*v, "url");
  if (const auto* c = v->find("cuda")) {
    if (c->is_string()) s.cuda = c->str_val;
    else if (c->is_number()) s.cuda = std::to_string(c->int_val);
  }
  s.render_mode = str_of(*v, "render_mode");
  s.known = s.index.has_value() || !s.url.empty();
  return s;
}

SigLabel split_label_of(const jl::Value* splits, std::string_view split) {
  if (!splits || !splits->is_object()) return SigLabel::None;
  const SigLabel l = sig_label_from(str_of(*splits, split));
  return l == SigLabel::Mixed ? SigLabel::None : l;
}

bool parse_root(std::string_view json, jl::Value& root, std::string* error) {
  if (!jl::parse(json, root)) {
    if (error) *error = "invalid JSON";
    return false;
  }
  return true;
}

// Compare optionals with "missing last" in both directions.
template <typename T>
int cmp_missing_last(const std::optional<T>& a, const std::optional<T>& b, bool ascending) {
  if (!a && !b) return 0;
  if (!a) return 1;
  if (!b) return -1;
  if (*a == *b) return 0;
  const bool less = *a < *b;
  return (less == ascending) ? -1 : 1;
}

std::optional<double> value_of(const SplitScore& s) {
  return s.present ? std::optional<double>(s.value) : std::nullopt;
}

}  // namespace

// ---------------------------------------------------------------------------
// Lineage + leaderboard
// ---------------------------------------------------------------------------

bool parse_lineage_json(std::string_view json, std::vector<LineageNode>& out, std::string* error) {
  jl::Value root;
  if (!parse_root(json, root, error)) return false;
  const jl::Value* arr = root.is_array() ? &root : root.find("nodes");
  if (!arr || !arr->is_array()) {
    if (error) *error = "missing nodes array";
    return false;
  }
  out.clear();
  for (const auto& n : arr->arr_val) {
    if (!n.is_object()) continue;
    LineageNode node;
    node.name = str_of(n, "name");
    if (node.name.empty()) continue;
    node.agent = str_of(n, "agent");
    node.change = str_of(n, "change");
    node.shots = str_of(n, "shots");
    node.base = str_of(n, "base");
    node.base_label = str_of(n, "base_label");
    node.parent = str_of(n, "parent");
    node.parent_via = str_of(n, "parent_via");
    node.mtime = n.opt_int("mtime").value_or(0);
    node.dev = parse_split(n.find("dev"));
    node.eval = parse_split(n.find("eval"));
    if (const auto* seeds = n.find("seeds"); seeds && seeds->is_array()) {
      node.seeds_known = true;
      for (const auto& s : seeds->arr_val) {
        if (s.is_number()) node.seeds.push_back(static_cast<int>(s.int_val));
      }
    }
    node.verdict = str_of(n, "verdict");
    node.verdict_text = str_of(n, "verdict_text");
    node.journal = str_of(n, "journal");
    node.row_id = str_of(n, "row_id");
    node.sig = sig_label_from(str_of(n, "sig"));
    node.sig_dev = split_label_of(n.find("sig_splits"), "dev");
    node.sig_eval = split_label_of(n.find("sig_splits"), "eval");
    node.slot = slot_of(n.find("slot"));
    node.slot_warning = str_of(n, "slot_warning");
    node.base_rebased = str_of(n, "base_rebased");
    out.push_back(std::move(node));
  }
  return true;
}

std::string lineage_agent(const LineageNode& node) {
  if (!trim(node.agent).empty()) return lower(trim(node.agent));
  static const std::regex agent_re("^_agent_(gemini_[a-c]|[a-z0-9]+)_");
  std::smatch m;
  if (std::regex_search(node.name, m, agent_re)) return m[1].str();
  return {};
}

SeedClass seed_class(const LineageNode& node) {
  if (!node.seeds_known || node.seeds.empty()) return SeedClass::Unknown;
  const auto& std_seeds = run_seeds();
  return node.seeds == std_seeds ? SeedClass::Standard : SeedClass::Other;
}

std::string seeds_text(const LineageNode& node) {
  if (!node.seeds_known || node.seeds.empty()) return "?";
  std::string out;
  for (size_t i = 0; i < node.seeds.size(); ++i) {
    if (i) out += "/";
    out += std::to_string(node.seeds[i]);
  }
  return out;
}

VerdictTone verdict_tone(std::string_view verdict) {
  const std::string v = lower(trim(verdict));
  if (v == "keep") return VerdictTone::Keep;
  if (v == "drop") return VerdictTone::Drop;
  if (v == "candidate") return VerdictTone::Candidate;
  if (v == "locked") return VerdictTone::Locked;
  if (v == "invalid") return VerdictTone::Invalid;
  if (v == "pending") return VerdictTone::Pending;
  if (v == "superseded") return VerdictTone::Superseded;
  return VerdictTone::None;
}

const char* verdict_tone_hex(VerdictTone tone) {
  switch (tone) {
    case VerdictTone::Keep: return "#26a65b";
    case VerdictTone::Drop: return "#e0435e";
    case VerdictTone::Candidate: return "#f39c12";
    case VerdictTone::Locked: return "#3d8fe0";
    case VerdictTone::Invalid: return "#8e5ea2";
    case VerdictTone::Pending: return "#8f9bb3";
    case VerdictTone::Superseded: return "#6c7a89";
    case VerdictTone::None: break;
  }
  return "";
}

std::vector<LineageRow> lineage_order(const std::vector<LineageNode>& nodes) {
  std::map<std::string, int> index;
  for (int i = 0; i < static_cast<int>(nodes.size()); ++i) index.emplace(nodes[i].name, i);
  std::map<std::string, std::vector<int>> kids;  // parent name -> children (name order via sort)
  std::vector<int> roots;
  for (int i = 0; i < static_cast<int>(nodes.size()); ++i) {
    const auto& p = nodes[i].parent;
    if (p.empty() || p == nodes[i].name || index.count(p) == 0) roots.push_back(i);
    else kids[p].push_back(i);
  }
  auto by_name = [&nodes](int a, int b) { return nodes[a].name < nodes[b].name; };
  std::sort(roots.begin(), roots.end(), by_name);
  for (auto& kv : kids) std::sort(kv.second.begin(), kv.second.end(), by_name);

  std::vector<LineageRow> out;
  std::vector<bool> seen(nodes.size(), false);
  // Iterative DFS (pre-order).
  auto walk = [&](int start) {
    std::vector<std::pair<int, int>> stack{{start, 0}};
    while (!stack.empty()) {
      auto [i, depth] = stack.back();
      stack.pop_back();
      if (seen[i]) continue;
      seen[i] = true;
      const auto it = kids.find(nodes[i].name);
      const int n_kids = it == kids.end() ? 0 : static_cast<int>(it->second.size());
      out.push_back({i, depth, n_kids});
      if (it != kids.end()) {
        for (auto k = it->second.rbegin(); k != it->second.rend(); ++k) {
          if (!seen[*k]) stack.emplace_back(*k, depth + 1);
        }
      }
    }
  };
  for (int r : roots) walk(r);
  // Anything left sits on a cycle: start from its smallest name.
  std::vector<int> rest;
  for (int i = 0; i < static_cast<int>(nodes.size()); ++i) {
    if (!seen[i]) rest.push_back(i);
  }
  std::sort(rest.begin(), rest.end(), by_name);
  for (int r : rest) walk(r);
  return out;
}

const char* board_column_label(BoardColumn column) {
  switch (column) {
    case BoardColumn::Run: return "Run";
    case BoardColumn::Agent: return "Agent";
    case BoardColumn::Dev: return "DEV";
    case BoardColumn::DevDelta: return "Δ DEV";
    case BoardColumn::Eval: return "EVAL";
    case BoardColumn::EvalDelta: return "Δ EVAL";
    case BoardColumn::Seeds: return "Seeds";
    case BoardColumn::Verdict: return "Verdict";
    case BoardColumn::Sig: return "Noise";
    case BoardColumn::Slot: return "Slot";
    case BoardColumn::Count: break;
  }
  return "";
}

std::vector<LineageNode> leaderboard(const std::vector<LineageNode>& nodes,
                                     const LeaderboardFilter& filter) {
  std::vector<LineageNode> out;
  const std::string agent_f = lower(trim(filter.agent));
  const std::string text_f = lower(trim(filter.text));
  for (const auto& n : nodes) {
    if (!agent_f.empty()) {
      const std::string a = lineage_agent(n);
      if (agent_f == "(other)") {
        if (!a.empty()) continue;
      } else if (a.compare(0, agent_f.size(), agent_f) != 0) {
        continue;
      }
    }
    if (!filter.verdict.empty()) {
      if (filter.verdict == "(none)") {
        if (!n.verdict.empty()) continue;
      } else if (lower(n.verdict) != lower(filter.verdict)) {
        continue;
      }
    }
    const SeedClass sc = seed_class(n);
    if (filter.seeds == LeaderboardFilter::Seeds::StandardOnly && sc != SeedClass::Standard) continue;
    if (filter.seeds == LeaderboardFilter::Seeds::OtherOnly && sc == SeedClass::Standard) continue;
    if (!text_f.empty() && lower(n.name + "\n" + n.change).find(text_f) == std::string::npos) continue;
    if (!sig_matches(n.sig, filter.sig)) continue;
    out.push_back(n);
  }
  return out;
}

void sort_leaderboard(std::vector<LineageNode>& rows, BoardColumn column, bool ascending) {
  auto text_cmp = [ascending](const std::string& a, const std::string& b) {
    if (a.empty() != b.empty()) return a.empty() ? 1 : -1;  // empty last
    if (a == b) return 0;
    return ((a < b) == ascending) ? -1 : 1;
  };
  std::stable_sort(rows.begin(), rows.end(), [&](const LineageNode& a, const LineageNode& b) {
    int c = 0;
    switch (column) {
      case BoardColumn::Run: c = text_cmp(a.name, b.name); break;
      case BoardColumn::Agent: c = text_cmp(lineage_agent(a), lineage_agent(b)); break;
      case BoardColumn::Dev: c = cmp_missing_last(value_of(a.dev), value_of(b.dev), ascending); break;
      case BoardColumn::DevDelta:
        c = cmp_missing_last(a.dev.present ? a.dev.delta : std::nullopt,
                             b.dev.present ? b.dev.delta : std::nullopt, ascending);
        break;
      case BoardColumn::Eval: c = cmp_missing_last(value_of(a.eval), value_of(b.eval), ascending); break;
      case BoardColumn::EvalDelta:
        c = cmp_missing_last(a.eval.present ? a.eval.delta : std::nullopt,
                             b.eval.present ? b.eval.delta : std::nullopt, ascending);
        break;
      case BoardColumn::Seeds: c = text_cmp(seeds_text(a), seeds_text(b)); break;
      case BoardColumn::Verdict: c = text_cmp(a.verdict, b.verdict); break;
      case BoardColumn::Sig: c = text_cmp(sig_label_key(a.sig), sig_label_key(b.sig)); break;
      case BoardColumn::Slot:
        c = cmp_missing_last(a.slot.known ? a.slot.index : std::nullopt,
                             b.slot.known ? b.slot.index : std::nullopt, ascending);
        break;
      case BoardColumn::Count: break;
    }
    return c < 0;
  });
}

std::vector<std::string> lineage_verdicts(const std::vector<LineageNode>& nodes) {
  std::set<std::string> vs;
  bool none = false;
  for (const auto& n : nodes) {
    if (n.verdict.empty()) none = true;
    else vs.insert(n.verdict);
  }
  std::vector<std::string> out;
  for (const auto& v : allowed_verdicts()) {
    if (vs.count(v)) out.push_back(v);
  }
  for (const auto& v : vs) {
    if (std::find(out.begin(), out.end(), v) == out.end()) out.push_back(v);
  }
  if (none) out.push_back("(none)");
  return out;
}

std::vector<std::string> lineage_agents(const std::vector<LineageNode>& nodes) {
  std::set<std::string> agents;
  bool other = false;
  for (const auto& n : nodes) {
    const std::string a = lineage_agent(n);
    if (a.empty()) other = true;
    else agents.insert(a);
  }
  std::vector<std::string> out(agents.begin(), agents.end());
  if (other) out.push_back("(other)");
  return out;
}

// ---------------------------------------------------------------------------
// Queue watcher
// ---------------------------------------------------------------------------

bool parse_comfy_queue_json(std::string_view json, ComfyQueue& out, std::string* error) {
  jl::Value root;
  if (!parse_root(json, root, error)) return false;
  if (!root.is_object()) {
    if (error) *error = "queue is not an object";
    return false;
  }
  out = ComfyQueue{};
  out.running = static_cast<int>(root.opt_int("running").value_or(0));
  out.pending = static_cast<int>(root.opt_int("pending").value_or(0));
  if (const auto* items = root.find("items"); items && items->is_array()) {
    for (const auto& it : items->arr_val) {
      if (!it.is_object()) continue;
      ComfyQueueItem item;
      item.state = str_of(it, "state");
      item.number = it.opt_int("number");
      item.prompt_id = str_of(it, "prompt_id");
      item.nodes = static_cast<int>(it.opt_int("nodes").value_or(0));
      out.items.push_back(std::move(item));
    }
  }
  return true;
}

std::string parse_gpu_lock_json(std::string_view json) {
  jl::Value root;
  if (!jl::parse(json, root) || !root.is_object()) return {};
  const std::string lock = str_of(root, "lock");
  return (lock == "held" || lock == "free") ? lock : std::string();
}

bool parse_gpu_lock_state_json(std::string_view json, GpuLockState& out) {
  jl::Value root;
  out = GpuLockState{};
  if (!jl::parse(json, root) || !root.is_object()) return false;
  auto lock_of = [](const jl::Value& v) {
    const std::string lock = str_of(v, "lock");
    return (lock == "held" || lock == "free") ? lock : std::string();
  };
  out.lock = lock_of(root);
  if (const auto* slots = root.find("slots"); slots && slots->is_array()) {
    for (const auto& s : slots->arr_val) {
      if (!s.is_object()) continue;
      SlotLock sl;
      sl.slot = slot_of(&s);
      sl.lock = lock_of(s);
      out.pool.push_back(std::move(sl));
    }
  }
  return !out.lock.empty() || !out.pool.empty();
}

std::string comfy_queue_text(const ComfyQueue& q) {
  if (q.running == 0 && q.pending == 0) return "idle (queue empty)";
  std::string out = std::to_string(q.running) + " running, " + std::to_string(q.pending) + " pending";
  for (const auto& it : q.items) {
    if (it.state == "running") {
      out += " · now: " + it.prompt_id.substr(0, 8);
      if (it.number) out += " (#" + std::to_string(*it.number) + ")";
      break;
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// Sweep launcher
// ---------------------------------------------------------------------------

std::vector<std::string> split_sweep_values(std::string_view text) {
  std::vector<std::string> out;
  std::string cur;
  auto flush = [&]() {
    std::string t = trim(cur);
    if (!t.empty()) out.push_back(t);
    cur.clear();
  };
  for (char c : text) {
    if (c == ',' || c == '\n' || c == '\r' || c == ';') flush();
    else cur += c;
  }
  flush();
  return out;
}

namespace {
std::string replace_all(std::string s, std::string_view from, std::string_view to) {
  size_t pos = 0;
  while ((pos = s.find(from, pos)) != std::string::npos) {
    s.replace(pos, from.size(), to);
    pos += to.size();
  }
  return s;
}
}  // namespace

std::vector<LaunchForm> expand_sweep(const LaunchForm& tmpl, const std::vector<std::string>& values) {
  std::vector<LaunchForm> out;
  for (size_t i = 0; i < values.size(); ++i) {
    LaunchForm f = tmpl;
    f.name = trim(tmpl.name) + "_" + std::to_string(i + 1);
    f.edit = replace_all(trim(tmpl.edit), "{v}", values[i]);
    out.push_back(std::move(f));
  }
  return out;
}

std::string validate_sweep(const LaunchForm& tmpl, const std::vector<std::string>& values,
                           const std::vector<std::string>& existing_runs) {
  if (trim(tmpl.edit).find("{v}") == std::string::npos) {
    return "The edit template needs a {v} placeholder, e.g. w['cfg']={v}.";
  }
  if (values.empty()) return "List at least one value, e.g. 3.0, 3.5, 4.0.";
  if (static_cast<int>(values.size()) > kSweepMax) {
    return "A sweep is capped at " + std::to_string(kSweepMax) + " values (got " +
           std::to_string(values.size()) + ").";
  }
  std::set<std::string> seen;
  for (const auto& v : values) {
    if (v.size() > 200) return "Value '" + v.substr(0, 20) + "…' is too long.";
    if (!seen.insert(v).second) return "Value '" + v + "' is listed twice.";
  }
  for (const auto& f : expand_sweep(tmpl, values)) {
    const std::string err = validate_launch(f, existing_runs);
    if (!err.empty()) return f.name + ": " + err;
  }
  return {};
}

std::string sweep_body_json(const LaunchForm& tmpl, const std::vector<std::string>& values) {
  std::vector<jl::Value> vals;
  for (const auto& v : values) vals.push_back(jl::Value::string(v));
  std::vector<std::pair<std::string, jl::Value>> f;
  f.emplace_back("name", jl::Value::string(trim(tmpl.name)));
  f.emplace_back("agent", jl::Value::string(lower(trim(tmpl.agent))));
  f.emplace_back("base", jl::Value::string(trim(tmpl.base)));
  f.emplace_back("shots", jl::Value::string(normalize_shots(tmpl.shots)));
  f.emplace_back("template", jl::Value::string(trim(tmpl.edit)));
  f.emplace_back("values", jl::Value::array(std::move(vals)));
  // Optional flags for every job of the sweep: sent only when ticked.
  if (tmpl.rebase) f.emplace_back("rebase", jl::Value::boolean(true));
  if (tmpl.extra) f.emplace_back("extra", jl::Value::boolean(true));
  return jl::dump(jl::Value::object(std::move(f)));
}

// ---------------------------------------------------------------------------
// Journal row from a run
// ---------------------------------------------------------------------------

std::string run_short_id(std::string_view run_name, std::string_view agent) {
  const std::string name(run_name);
  std::string a = lower(trim(agent));
  if (a.empty()) {
    LineageNode n;
    n.name = name;
    a = lineage_agent(n);
  }
  if (!a.empty()) {
    const std::string prefix = "_agent_" + a + "_";
    if (name.compare(0, prefix.size(), prefix) == 0 && name.size() > prefix.size()) {
      return name.substr(prefix.size());
    }
  }
  return name;
}

std::string journal_score_text(const std::optional<MetricPair>& pair) {
  if (!pair || !pair->value) return {};
  std::string out = format_score(*pair->value);
  if (pair->base) {
    // Delta of the 4-decimal values, as the journal shows both numbers.
    const double v = std::round(*pair->value * 1e4) / 1e4;
    const double b = std::round(*pair->base * 1e4) / 1e4;
    std::string d = format_delta(v - b);
    if (d.rfind("±", 0) == 0) d = "+" + d.substr(std::string("±").size());
    out += " (" + d + ")";
  }
  return out;
}

std::string journal_shots_text(std::string_view shots) {
  const std::string n = normalize_shots(shots);
  if (n == "all") return "all";
  return replace_all(n, ",", ", ");
}

AddRowForm journal_row_from_run(const RunDetail& run, const std::vector<ExperimentRow>& rows) {
  AddRowForm f;
  f.id = run_short_id(run.name);
  f.base = run.base;
  for (const auto& r : rows) {
    if (!run.base.empty() && r.run == run.base && !r.id.empty()) {
      f.base = r.id;
      break;
    }
  }
  f.shots = run.shots.empty() ? std::string() : journal_shots_text(run.shots);
  // One table cell: lines joined. Pipes stay as written: the server escapes them
  // when it writes the row, so `a | b` in an edit survives the round trip.
  std::string change;
  size_t start = 0;
  while (start <= run.change.size()) {
    size_t nl = run.change.find('\n', start);
    if (nl == std::string::npos) nl = run.change.size();
    const std::string line = trim(std::string_view(run.change).substr(start, nl - start));
    if (!line.empty()) change += (change.empty() ? "" : "; ") + line;
    start = nl + 1;
  }
  f.change = change;
  f.dev = journal_score_text(run.metric("dev", "composite_score"));
  f.eval = journal_score_text(run.metric("eval", "composite_score"));
  f.run = run.name;
  return f;
}

}  // namespace rp::dashboard::research
