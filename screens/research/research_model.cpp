#include "research_model.hpp"

#include <algorithm>
#include <cctype>
#include <charconv>
#include <cmath>
#include <cstdio>
#include <regex>
#include <set>

#include "json_lite.hpp"

namespace rp::dashboard::research {

namespace jl = rp::dashboard::research::json_lite;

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

bool contains_ci(std::string_view hay, std::string_view needle) {
  if (needle.empty()) return true;
  return lower(hay).find(lower(needle)) != std::string::npos;
}

std::optional<double> opt_number(const jl::Value* v) {
  if (!v || !v->is_number()) return std::nullopt;
  return v->double_val;
}

std::optional<double> opt_number(const jl::Value& obj, std::string_view key) {
  return opt_number(obj.find(key));
}

std::string str_or_empty(const jl::Value& obj, std::string_view key) {
  const auto* v = obj.find(key);
  if (!v) return {};
  if (v->is_string()) return v->str_val;
  return {};
}

bool parse_root(std::string_view json, jl::Value& root, std::string* error) {
  if (!jl::parse(json, root)) {
    if (error) *error = "invalid JSON";
    return false;
  }
  return true;
}

ScoreCell parse_score_cell(const jl::Value* v) {
  ScoreCell c;
  if (!v || !v->is_object()) return c;
  c.present = true;
  c.value = opt_number(*v, "value");
  c.delta = opt_number(*v, "delta");
  c.text = str_or_empty(*v, "text");
  return c;
}

ScoreTriple parse_triple(const jl::Value* v) {
  ScoreTriple t;
  if (!v || !v->is_object()) return t;
  t.present = true;
  t.base = opt_number(*v, "base");
  t.value = opt_number(*v, "value");
  t.delta = opt_number(*v, "delta");
  if (!t.delta && t.base && t.value) t.delta = *t.value - *t.base;
  return t;
}

std::vector<std::string> string_array(const jl::Value* v) {
  std::vector<std::string> out;
  if (!v || !v->is_array()) return out;
  for (const auto& item : v->arr_val) {
    if (item.is_string()) out.push_back(item.str_val);
  }
  return out;
}

void put(std::vector<std::pair<std::string, jl::Value>>& fields, const char* key,
         const std::string& value) {
  fields.emplace_back(key, jl::Value::string(value));
}

// Pretty JSON dump with two-space indentation (json_lite::dump is compact).
void pretty_into(std::string& out, const jl::Value& v, int depth) {
  const std::string pad(static_cast<size_t>(depth) * 2, ' ');
  const std::string pad_in(static_cast<size_t>(depth + 1) * 2, ' ');
  if (v.is_object()) {
    if (v.obj_val.empty()) {
      out += "{}";
      return;
    }
    out += "{\n";
    for (size_t i = 0; i < v.obj_val.size(); ++i) {
      out += pad_in + jl::dump(jl::Value::string(v.obj_val[i].first)) + ": ";
      pretty_into(out, v.obj_val[i].second, depth + 1);
      if (i + 1 < v.obj_val.size()) out += ",";
      out += "\n";
    }
    out += pad + "}";
  } else if (v.is_array()) {
    if (v.arr_val.empty()) {
      out += "[]";
      return;
    }
    out += "[\n";
    for (size_t i = 0; i < v.arr_val.size(); ++i) {
      out += pad_in;
      pretty_into(out, v.arr_val[i], depth + 1);
      if (i + 1 < v.arr_val.size()) out += ",";
      out += "\n";
    }
    out += pad + "]";
  } else {
    out += jl::dump(v);
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// Journals
// ---------------------------------------------------------------------------

const std::vector<std::string>& allowed_verdicts() {
  static const std::vector<std::string> v = {"keep",    "drop",    "candidate", "locked",
                                             "invalid", "pending", "superseded"};
  return v;
}

bool is_allowed_verdict(std::string_view verdict) {
  const auto& v = allowed_verdicts();
  return std::find(v.begin(), v.end(), verdict) != v.end();
}

std::string JournalDetail::front(std::string_view key) const {
  for (const auto& kv : front_matter) {
    if (kv.first == key) return kv.second;
  }
  return {};
}

std::vector<ExperimentRow> JournalDetail::all_rows() const {
  std::vector<ExperimentRow> out;
  for (const auto& s : sessions) {
    for (auto r : s.rows) {
      r.session_date = s.date;
      r.session_title = s.title;
      r.session_anchor = s.anchor;
      out.push_back(std::move(r));
    }
  }
  return out;
}

bool parse_journals_json(std::string_view json, std::vector<JournalSummary>& out,
                         std::string* error) {
  jl::Value root;
  if (!parse_root(json, root, error)) return false;
  const jl::Value* arr = root.is_array() ? &root : root.find("journals");
  if (!arr || !arr->is_array()) {
    if (error) *error = "missing journals array";
    return false;
  }
  out.clear();
  for (const auto& j : arr->arr_val) {
    if (!j.is_object()) continue;
    JournalSummary s;
    s.id = str_or_empty(j, "id");
    if (s.id.empty()) continue;
    s.title = str_or_empty(j, "title");
    s.pipeline = str_or_empty(j, "pipeline");
    s.status = str_or_empty(j, "status");
    s.baseline = str_or_empty(j, "baseline");
    s.candidate = str_or_empty(j, "candidate");
    s.updated = str_or_empty(j, "updated");
    s.path = str_or_empty(j, "path");
    s.rows = static_cast<int>(j.int_or("rows", 0));
    s.errors = static_cast<int>(j.int_or("errors", 0));
    out.push_back(std::move(s));
  }
  return true;
}

bool parse_journal_detail_json(std::string_view json, JournalDetail& out, std::string* error) {
  jl::Value root;
  if (!parse_root(json, root, error)) return false;
  if (!root.is_object()) {
    if (error) *error = "journal is not an object";
    return false;
  }
  out = JournalDetail{};
  out.id = str_or_empty(root, "id");
  out.path = str_or_empty(root, "path");
  if (const auto* fm = root.find("front_matter"); fm && fm->is_object()) {
    for (const auto& kv : fm->obj_val) {
      std::string val;
      if (kv.second.is_string()) val = kv.second.str_val;
      else if (!kv.second.is_null()) val = jl::dump(kv.second);
      out.front_matter.emplace_back(kv.first, val);
    }
  }
  if (const auto* secs = root.find("sections"); secs && secs->is_array()) {
    for (const auto& s : secs->arr_val) {
      if (!s.is_object()) continue;
      JournalSection sec;
      sec.heading = str_or_empty(s, "heading");
      sec.anchor = str_or_empty(s, "anchor");
      sec.level = static_cast<int>(s.int_or("level", 2));
      sec.markdown = str_or_empty(s, "markdown");
      out.sections.push_back(std::move(sec));
    }
  }
  if (const auto* sess = root.find("sessions"); sess && sess->is_array()) {
    for (const auto& s : sess->arr_val) {
      if (!s.is_object()) continue;
      JournalSession js;
      js.date = str_or_empty(s, "date");
      js.title = str_or_empty(s, "title");
      js.anchor = str_or_empty(s, "anchor");
      js.narrative = str_or_empty(s, "narrative");
      if (const auto* rows = s.find("rows"); rows && rows->is_array()) {
        for (const auto& r : rows->arr_val) {
          if (!r.is_object()) continue;
          ExperimentRow row;
          row.id = str_or_empty(r, "id");
          row.base = str_or_empty(r, "base");
          row.shots = str_or_empty(r, "shots");
          row.change = str_or_empty(r, "change");
          row.dev = parse_score_cell(r.find("dev"));
          row.eval = parse_score_cell(r.find("eval"));
          row.verdict = str_or_empty(r, "verdict");
          row.verdict_text = str_or_empty(r, "verdict_text");
          if (row.verdict_text.empty()) row.verdict_text = row.verdict;
          row.run = str_or_empty(r, "run");
          js.rows.push_back(std::move(row));
        }
      }
      out.sessions.push_back(std::move(js));
    }
  }
  if (const auto* errs = root.find("errors"); errs && errs->is_array()) {
    for (const auto& e : errs->arr_val) {
      if (!e.is_object()) continue;
      out.errors.push_back({static_cast<int>(e.int_or("line", 0)), str_or_empty(e, "message")});
    }
  }
  return true;
}

std::string strip_markdown_inline(std::string_view text) {
  std::string out;
  out.reserve(text.size());
  for (size_t i = 0; i < text.size(); ++i) {
    const char c = text[i];
    if (c == '`' || c == '*') continue;
    if (c == '_' && i + 1 < text.size() && text[i + 1] == '_') {
      ++i;
      continue;
    }
    out.push_back(c);
  }
  return trim(out);
}

bool is_bold_cell(std::string_view text) {
  const std::string t = trim(text);
  return t.size() >= 4 && t.compare(0, 2, "**") == 0 && t.compare(t.size() - 2, 2, "**") == 0;
}

bool row_matches(const ExperimentRow& row, const RowFilter& filter) {
  if (!filter.verdict.empty() && lower(row.verdict) != lower(filter.verdict)) return false;
  if (!filter.base.empty() && lower(trim(row.base)) != lower(trim(filter.base))) return false;
  if (!filter.shots.empty()) {
    const std::string want = lower(trim(filter.shots));
    const std::string have = lower(strip_markdown_inline(row.shots));
    if (want == "all") {
      if (have != "all") return false;
    } else if (have.find(want) == std::string::npos) {
      return false;
    }
  }
  if (!filter.text.empty()) {
    const std::string hay = row.id + "\n" + strip_markdown_inline(row.change) + "\n" + row.run +
                            "\n" + row.verdict_text + "\n" + row.session_title + "\n" +
                            row.base + "\n" + row.shots;
    if (!contains_ci(hay, filter.text)) return false;
  }
  return true;
}

std::vector<ExperimentRow> filter_rows(const std::vector<ExperimentRow>& rows,
                                       const RowFilter& filter) {
  std::vector<ExperimentRow> out;
  for (const auto& r : rows) {
    if (row_matches(r, filter)) out.push_back(r);
  }
  return out;
}

const char* row_column_label(RowColumn column) {
  switch (column) {
    case RowColumn::Session: return "Session";
    case RowColumn::Id: return "ID";
    case RowColumn::Base: return "Base";
    case RowColumn::Shots: return "Shots";
    case RowColumn::Change: return "Change";
    case RowColumn::Dev: return "DEV";
    case RowColumn::Eval: return "EVAL";
    case RowColumn::Verdict: return "Verdict";
    case RowColumn::Run: return "Run";
    case RowColumn::Count: break;
  }
  return "";
}

void sort_rows(std::vector<ExperimentRow>& rows, RowColumn column, bool ascending) {
  auto text_key = [column](const ExperimentRow& r) -> std::string {
    switch (column) {
      case RowColumn::Session: return r.session_date;
      case RowColumn::Id: return lower(r.id);
      case RowColumn::Base: return lower(r.base);
      case RowColumn::Shots: return lower(strip_markdown_inline(r.shots));
      case RowColumn::Change: return lower(strip_markdown_inline(r.change));
      case RowColumn::Verdict: return lower(r.verdict.empty() ? r.verdict_text : r.verdict);
      case RowColumn::Run: return lower(r.run);
      default: return {};
    }
  };
  if (column == RowColumn::Dev || column == RowColumn::Eval) {
    const bool dev = column == RowColumn::Dev;
    std::stable_sort(rows.begin(), rows.end(),
                     [dev, ascending](const ExperimentRow& a, const ExperimentRow& b) {
                       const auto& ca = dev ? a.dev : a.eval;
                       const auto& cb = dev ? b.dev : b.eval;
                       if (!ca.value && !cb.value) return false;
                       if (!ca.value) return false;  // missing last
                       if (!cb.value) return true;
                       return ascending ? *ca.value < *cb.value : *ca.value > *cb.value;
                     });
    return;
  }
  std::stable_sort(rows.begin(), rows.end(),
                   [&text_key, ascending](const ExperimentRow& a, const ExperimentRow& b) {
                     const std::string ka = text_key(a);
                     const std::string kb = text_key(b);
                     return ascending ? ka < kb : ka > kb;
                   });
}

std::vector<std::string> distinct_bases(const std::vector<ExperimentRow>& rows) {
  std::vector<std::string> out;
  std::set<std::string> seen;
  for (const auto& r : rows) {
    const std::string b = trim(r.base);
    if (b.empty() || !seen.insert(b).second) continue;
    out.push_back(b);
  }
  return out;
}

DeltaTone delta_tone(std::optional<double> delta) {
  if (!delta) return DeltaTone::None;
  if (*delta > 0.0) return DeltaTone::Positive;
  if (*delta < 0.0) return DeltaTone::Negative;
  return DeltaTone::Neutral;
}

DeltaTone delta_tone(const ScoreCell& cell) {
  if (!cell.present) return DeltaTone::None;
  return delta_tone(cell.delta);
}

RowHighlight row_highlight(std::string_view verdict) {
  const std::string v = lower(verdict);
  if (v == "keep") return RowHighlight::Keep;
  if (v == "candidate") return RowHighlight::Candidate;
  if (v == "locked") return RowHighlight::Locked;
  return RowHighlight::None;
}

StatusTone journal_status_tone(std::string_view status) {
  const std::string s = lower(trim(status));
  if (s == "active") return StatusTone::Active;
  if (s == "paused") return StatusTone::Paused;
  if (s == "closed") return StatusTone::Closed;
  return StatusTone::Other;
}

std::string format_score(double value, int decimals) {
  // Locale-independent: Qt sets LC_NUMERIC from the environment, and a comma
  // decimal (e.g. pt_PT) would break the journal's score format.
  char buf[64];
  const auto res = std::to_chars(buf, buf + sizeof buf, value, std::chars_format::fixed, decimals);
  if (res.ec != std::errc()) return "nan";
  return std::string(buf, res.ptr);
}

std::string format_delta(double delta, int decimals) {
  const double rounded = std::round(delta * std::pow(10.0, decimals)) / std::pow(10.0, decimals);
  std::string mag = format_score(std::fabs(rounded), decimals);
  if (rounded > 0) return "+" + mag;
  if (rounded < 0) return "−" + mag;
  return "±" + mag;
}

// --- append forms --------------------------------------------------------------

std::string validate_add_row(const AddRowForm& form, const std::vector<std::string>& existing_ids) {
  if (trim(form.id).empty()) return "ID is required.";
  if (trim(form.id).find('|') != std::string::npos ||
      trim(form.change).find('|') != std::string::npos ||
      trim(form.base).find('|') != std::string::npos ||
      trim(form.shots).find('|') != std::string::npos ||
      trim(form.run).find('|') != std::string::npos ||
      trim(form.dev).find('|') != std::string::npos ||
      trim(form.eval).find('|') != std::string::npos) {
    return "Cells cannot contain '|' (it would break the journal table).";
  }
  for (const auto& id : existing_ids) {
    if (lower(id) == lower(trim(form.id))) {
      return "ID '" + trim(form.id) + "' already exists in this journal (IDs are unique).";
    }
  }
  if (trim(form.base).empty()) return "Base is required (the ID or name the change applies to).";
  if (trim(form.shots).empty()) return "Shots is required (`all` or a comma list).";
  if (trim(form.change).empty()) return "Change is required (one atomic change).";
  if (trim(form.verdict).empty()) return "Pick a verdict.";
  if (!is_allowed_verdict(trim(form.verdict))) {
    return "Verdict must be one of keep, drop, candidate, locked, invalid, pending, superseded.";
  }
  if (trim(form.run).empty()) return "Run is required (the run folder).";
  if (form.id.find('\n') != std::string::npos || form.change.find('\n') != std::string::npos) {
    return "Cells must be a single line.";
  }
  return {};
}

std::string add_row_body_json(const AddRowForm& form) {
  std::vector<std::pair<std::string, jl::Value>> f;
  if (!trim(form.session_anchor).empty()) put(f, "session_anchor", trim(form.session_anchor));
  put(f, "id", trim(form.id));
  put(f, "base", trim(form.base));
  put(f, "shots", trim(form.shots));
  put(f, "change", trim(form.change));
  put(f, "dev", trim(form.dev).empty() ? std::string("—") : trim(form.dev));
  put(f, "eval", trim(form.eval).empty() ? std::string("—") : trim(form.eval));
  put(f, "verdict", trim(form.verdict));
  put(f, "run", trim(form.run));
  return jl::dump(jl::Value::object(std::move(f)));
}

std::string validate_new_session(const NewSessionForm& form) {
  static const std::regex date_re("^\\d{4}-\\d{2}-\\d{2}$");
  if (!std::regex_match(trim(form.date), date_re)) return "Date must be YYYY-MM-DD.";
  const std::string t = trim(form.title);
  if (t.empty()) return "Title is required.";
  if (t.find('\n') != std::string::npos) return "Title must be a single line.";
  return {};
}

std::string new_session_body_json(const NewSessionForm& form) {
  std::vector<std::pair<std::string, jl::Value>> f;
  put(f, "date", trim(form.date));
  put(f, "title", trim(form.title));
  put(f, "narrative", form.narrative);
  return jl::dump(jl::Value::object(std::move(f)));
}

std::string server_error_message(std::string_view body) {
  jl::Value root;
  if (body.empty() || !jl::parse(body, root) || !root.is_object()) return {};
  std::string msg = root.string_or("error");
  if (msg.empty()) msg = root.string_or("message");
  if (msg.empty()) msg = root.string_or("detail");
  return msg;
}

// ---------------------------------------------------------------------------
// Runs
// ---------------------------------------------------------------------------

const std::vector<std::string>& dev_shots() {
  static const std::vector<std::string> v = {"dev1_cap",         "dev2_bucket",
                                             "dev3_gym",         "dev4_behind",
                                             "dev5_cheer_stand", "dev6_cheer_shock",
                                             "dev7_bikini_up",   "dev8_closeup"};
  return v;
}

const std::vector<int>& run_seeds() {
  static const std::vector<int> v = {101, 202};
  return v;
}

bool parse_runs_json(std::string_view json, std::vector<RunSummary>& out, std::string* root_out,
                     std::string* error) {
  jl::Value root;
  if (!parse_root(json, root, error)) return false;
  const jl::Value* arr = root.is_array() ? &root : root.find("runs");
  if (!arr || !arr->is_array()) {
    if (error) *error = "missing runs array";
    return false;
  }
  if (root_out && root.is_object()) *root_out = str_or_empty(root, "root");
  out.clear();
  for (const auto& r : arr->arr_val) {
    if (!r.is_object()) continue;
    RunSummary s;
    s.name = str_or_empty(r, "name");
    if (s.name.empty()) continue;
    s.agent = str_or_empty(r, "agent");
    s.change = str_or_empty(r, "change");
    s.shots = str_or_empty(r, "shots");
    s.base = str_or_empty(r, "base");
    s.mtime = r.int_or("mtime", 0);
    s.dev = parse_triple(r.find("dev"));
    s.eval = parse_triple(r.find("eval"));
    s.n_images = static_cast<int>(r.int_or("n_images", 0));
    if (const auto* sfw = r.find("sfw"); sfw && sfw->is_object()) {
      s.sfw_checked = static_cast<int>(sfw->int_or("checked", 0));
      s.sfw_total = static_cast<int>(sfw->int_or("total", 0));
    }
    s.has_sfw_note = r.bool_or("has_sfw_note", false);
    out.push_back(std::move(s));
  }
  return true;
}

bool run_needs_attention(const RunSummary& run) {
  return run.has_sfw_note || run.sfw_checked < run.sfw_total;
}

std::string run_agent_of(const RunSummary& run) {
  if (!trim(run.agent).empty()) return lower(trim(run.agent));
  static const std::string prefix = "_agent_";
  if (run.name.compare(0, prefix.size(), prefix) == 0) {
    const size_t end = run.name.find('_', prefix.size());
    if (end != std::string::npos && end > prefix.size()) {
      return run.name.substr(prefix.size(), end - prefix.size());
    }
  }
  return {};
}

std::vector<std::string> run_agents(const std::vector<RunSummary>& runs) {
  std::set<std::string> agents;
  bool other = false;
  for (const auto& r : runs) {
    const std::string a = run_agent_of(r);
    if (a.empty()) other = true;
    else agents.insert(a);
  }
  std::vector<std::string> out(agents.begin(), agents.end());
  if (other) out.push_back("(other)");
  return out;
}

std::vector<RunSummary> filter_runs(const std::vector<RunSummary>& runs, const RunFilter& filter) {
  std::vector<RunSummary> out;
  for (const auto& r : runs) {
    if (!filter.agent.empty()) {
      const std::string a = run_agent_of(r);
      if (filter.agent == "(other)") {
        if (!a.empty()) continue;
      } else if (a != lower(filter.agent)) {
        continue;
      }
    }
    if (!filter.text.empty() &&
        !contains_ci(r.name + "\n" + r.change + "\n" + r.base, filter.text)) {
      continue;
    }
    out.push_back(r);
  }
  return out;
}

void sort_runs_newest_first(std::vector<RunSummary>& runs) {
  std::stable_sort(runs.begin(), runs.end(), [](const RunSummary& a, const RunSummary& b) {
    if (a.mtime != b.mtime) return a.mtime > b.mtime;
    return a.name < b.name;
  });
}

std::optional<MetricPair> RunDetail::metric(std::string_view split, std::string_view name) const {
  auto it = scores.find(std::string(split));
  if (it == scores.end()) return std::nullopt;
  for (const auto& kv : it->second) {
    if (kv.first == name) return kv.second;
  }
  return std::nullopt;
}

std::optional<double> RunDetail::shot_delta(std::string_view split, std::string_view file) const {
  auto it = shot_deltas.find(std::string(split));
  if (it == shot_deltas.end()) return std::nullopt;
  auto f = it->second.find(std::string(file));
  if (f == it->second.end()) return std::nullopt;
  return f->second;
}

bool parse_run_detail_json(std::string_view json, RunDetail& out, std::string* error) {
  jl::Value root;
  if (!parse_root(json, root, error)) return false;
  if (!root.is_object()) {
    if (error) *error = "run is not an object";
    return false;
  }
  out = RunDetail{};
  out.name = str_or_empty(root, "name");
  out.change = str_or_empty(root, "change");
  out.base = str_or_empty(root, "base");
  out.shots = str_or_empty(root, "shots");
  if (const auto* cfg = root.find("config"); cfg && !cfg->is_null()) {
    pretty_into(out.config_json, *cfg, 0);
  }
  if (const auto* sc = root.find("scores"); sc && sc->is_object()) {
    for (const auto& split : sc->obj_val) {
      if (!split.second.is_object()) continue;
      auto& list = out.scores[split.first];
      for (const auto& m : split.second.obj_val) {
        MetricPair p;
        if (m.second.is_array()) {
          if (m.second.arr_val.size() >= 2) {
            p.base = opt_number(&m.second.arr_val[0]);
            p.value = opt_number(&m.second.arr_val[1]);
          } else if (m.second.arr_val.size() == 1) {
            p.value = opt_number(&m.second.arr_val[0]);
          }
        } else if (m.second.is_number()) {
          p.value = m.second.double_val;  // score JSON fallback: no base
        } else {
          continue;
        }
        list.emplace_back(m.first, p);
      }
    }
  }
  if (const auto* sd = root.find("shot_deltas"); sd && sd->is_object()) {
    for (const auto& split : sd->obj_val) {
      if (!split.second.is_object()) continue;
      auto& m = out.shot_deltas[split.first];
      for (const auto& kv : split.second.obj_val) {
        if (kv.second.is_number()) m[kv.first] = kv.second.double_val;
      }
    }
  }
  out.images = string_array(root.find("images"));
  out.full16 = string_array(root.find("full16"));
  out.base_images = string_array(root.find("base_images"));
  if (const auto* og = root.find("og"); og && og->is_object()) {
    for (const auto& kv : og->obj_val) {
      if (kv.second.is_string()) out.og.emplace_back(kv.first, kv.second.str_val);
    }
  }
  if (const auto* sfw = root.find("sfw"); sfw && sfw->is_object()) {
    for (const auto& kv : sfw->obj_val) {
      if (kv.second.is_bool()) out.sfw[kv.first] = kv.second.bool_val;
    }
  }
  out.notes = string_array(root.find("notes"));
  out.graphs = string_array(root.find("graphs"));
  return true;
}

std::vector<std::string> metric_order(const RunDetail& detail) {
  static const std::vector<std::string> known = {"composite_score", "dino_style_cos",
                                                 "dino_cos", "siglip_cos", "cel_low_zdist"};
  std::vector<std::string> out;
  std::set<std::string> present;
  for (const auto& split : detail.scores) {
    for (const auto& kv : split.second) present.insert(kv.first);
  }
  for (const auto& k : known) {
    if (present.count(k)) out.push_back(k);
  }
  for (const auto& split : detail.scores) {
    for (const auto& kv : split.second) {
      if (std::find(out.begin(), out.end(), kv.first) == out.end()) out.push_back(kv.first);
    }
  }
  return out;
}

bool metric_higher_is_better(std::string_view metric) {
  return metric != "cel_low_zdist";
}

DeltaTone metric_delta_tone(std::string_view metric, std::optional<double> delta) {
  if (delta && !metric_higher_is_better(metric)) delta = -*delta;
  return delta_tone(delta);
}

const char* image_set_param(ImageSet set) {
  switch (set) {
    case ImageSet::Run: return "run";
    case ImageSet::Full16: return "full16";
    case ImageSet::Base: return "base";
    case ImageSet::Og: return "og";
    case ImageSet::None: break;
  }
  return "";
}

std::string shot_file(std::string_view shot, int seed) {
  return std::string(shot) + "_s" + std::to_string(seed) + ".png";
}

namespace {
bool has(const std::vector<std::string>& v, const std::string& s) {
  return std::find(v.begin(), v.end(), s) != v.end();
}
}  // namespace

ImageRef run_image_for(const RunDetail& run, std::string_view shot, int seed) {
  const std::string f = shot_file(shot, seed);
  if (has(run.images, f)) return {ImageSet::Run, f};
  if (has(run.full16, f)) return {ImageSet::Full16, f};
  return {};
}

ImageRef base_image_for(const RunDetail& run, std::string_view shot, int seed) {
  const std::string f = shot_file(shot, seed);
  if (has(run.base_images, f)) return {ImageSet::Base, f};
  return {};
}

ImageRef og_image_for(const RunDetail& run, std::string_view shot) {
  for (const auto& kv : run.og) {
    if (kv.first == shot) return {ImageSet::Og, kv.first};
  }
  return {};
}

std::vector<std::string> shots_for(const RunDetail& run) {
  std::vector<std::string> out;
  auto mentioned = [&run](const std::string& shot) {
    for (const auto& kv : run.og) {
      if (kv.first == shot) return true;
    }
    for (int seed : run_seeds()) {
      const std::string f = shot_file(shot, seed);
      if (has(run.images, f) || has(run.full16, f) || has(run.base_images, f)) return true;
    }
    return false;
  };
  for (const auto& s : dev_shots()) {
    if (mentioned(s)) out.push_back(s);
  }
  for (const auto& kv : run.og) {
    if (std::find(out.begin(), out.end(), kv.first) == out.end()) out.push_back(kv.first);
  }
  return out;
}

std::string url_encode_component(std::string_view text) {
  static const char* hex = "0123456789ABCDEF";
  std::string out;
  for (unsigned char c : text) {
    if (std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') {
      out.push_back(static_cast<char>(c));
    } else {
      out.push_back('%');
      out.push_back(hex[c >> 4]);
      out.push_back(hex[c & 15]);
    }
  }
  return out;
}

std::string image_route(std::string_view run_name, const ImageRef& ref) {
  if (ref.set == ImageSet::None || ref.file.empty()) return {};
  return "/research/runs/" + url_encode_component(run_name) +
         "/image?file=" + url_encode_component(ref.file) + "&set=" + image_set_param(ref.set);
}

std::string sfw_put_body_json(const std::map<std::string, bool>& checks) {
  std::vector<std::pair<std::string, jl::Value>> f;
  for (const auto& kv : checks) f.emplace_back(kv.first, jl::Value::boolean(kv.second));
  return jl::dump(jl::Value::object(std::move(f)));
}

// --- launch -----------------------------------------------------------------

std::string launch_run_dir(const LaunchForm& form) {
  const std::string agent = lower(trim(form.agent));
  const std::string name = trim(form.name);
  if (agent.empty()) return name;
  return "_agent_" + agent + "_" + name;
}

std::string normalize_shots(std::string_view shots) {
  const std::string t = lower(trim(shots));
  if (t.empty() || t == "all") return "all";
  std::vector<std::string> parts;
  size_t start = 0;
  while (start <= t.size()) {
    size_t comma = t.find(',', start);
    if (comma == std::string::npos) comma = t.size();
    std::string p = trim(std::string_view(t).substr(start, comma - start));
    if (!p.empty() && std::find(parts.begin(), parts.end(), p) == parts.end()) parts.push_back(p);
    start = comma + 1;
  }
  // Canonical shot order.
  std::vector<std::string> out;
  for (const auto& s : dev_shots()) {
    if (std::find(parts.begin(), parts.end(), s) != parts.end()) out.push_back(s);
  }
  for (const auto& p : parts) {
    if (std::find(out.begin(), out.end(), p) == out.end()) out.push_back(p);
  }
  std::string joined;
  for (size_t i = 0; i < out.size(); ++i) {
    if (i) joined += ",";
    joined += out[i];
  }
  return joined;
}

std::string validate_launch(const LaunchForm& form, const std::vector<std::string>& existing_runs) {
  static const std::regex name_re("^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$");
  static const std::regex agent_re("^[a-z][a-z0-9_-]{0,31}$");
  const std::string name = trim(form.name);
  if (name.empty()) return "Name is required (e.g. g_cfg30b).";
  if (!std::regex_match(name, name_re)) {
    return "Name may use letters, digits, '_' and '-' only (max 64), starting with a letter or digit.";
  }
  const std::string agent = lower(trim(form.agent));
  if (agent.empty()) return "Agent is required (e.g. claude).";
  if (!std::regex_match(agent, agent_re)) return "Agent must be lowercase letters, digits, '_' or '-'.";
  if (trim(form.base).empty()) return "Pick a base run.";
  if (trim(form.base) == "_claude_lab") return "_claude_lab is the helper folder, not a run.";
  const std::string shots = normalize_shots(form.shots);
  if (shots != "all") {
    size_t start = 0;
    while (start <= shots.size()) {
      size_t comma = shots.find(',', start);
      if (comma == std::string::npos) comma = shots.size();
      const std::string s = shots.substr(start, comma - start);
      const auto& known = dev_shots();
      if (std::find(known.begin(), known.end(), s) == known.end()) {
        return "Unknown shot '" + s + "'. Use `all` or dev shot names such as dev3_gym.";
      }
      start = comma + 1;
    }
  }
  if (trim(form.edit).empty()) {
    return "Edit expression is required (Python with d, w, add_pos, add_neg, rep).";
  }
  const std::string dir = launch_run_dir(form);
  for (const auto& r : existing_runs) {
    if (r == dir) return "A run named " + dir + " already exists. Pick a new name.";
  }
  return {};
}

std::string launch_body_json(const LaunchForm& form) {
  std::vector<std::pair<std::string, jl::Value>> f;
  put(f, "name", trim(form.name));
  put(f, "agent", lower(trim(form.agent)));
  put(f, "base", trim(form.base));
  put(f, "shots", normalize_shots(form.shots));
  put(f, "edit", trim(form.edit));
  return jl::dump(jl::Value::object(std::move(f)));
}

namespace {
bool parse_job_value(const jl::Value& j, LaunchJob& out) {
  if (!j.is_object()) return false;
  out = LaunchJob{};
  out.id = str_or_empty(j, "id");
  if (out.id.empty()) {
    if (const auto* idv = j.find("id"); idv && idv->is_number()) out.id = std::to_string(idv->int_val);
  }
  out.status = str_or_empty(j, "status");
  out.name = str_or_empty(j, "name");
  out.log_tail = string_array(j.find("log_tail"));
  out.started = j.opt_int("started");
  out.ended = j.opt_int("ended");
  if (const auto* res = j.find("result"); res && res->is_object()) {
    out.has_result = true;
    out.result_dev = parse_triple(res->find("dev"));
    out.result_eval = parse_triple(res->find("eval"));
  }
  return !out.id.empty();
}
}  // namespace

bool parse_job_json(std::string_view json, LaunchJob& out, std::string* error) {
  jl::Value root;
  if (!parse_root(json, root, error)) return false;
  const jl::Value* j = root.find("job");
  if (!j) j = &root;
  if (!parse_job_value(*j, out)) {
    if (error) *error = "missing job";
    return false;
  }
  return true;
}

bool parse_jobs_json(std::string_view json, std::vector<LaunchJob>& out, std::string* error) {
  jl::Value root;
  if (!parse_root(json, root, error)) return false;
  const jl::Value* arr = root.is_array() ? &root : root.find("jobs");
  if (!arr || !arr->is_array()) {
    if (error) *error = "missing jobs array";
    return false;
  }
  out.clear();
  for (const auto& j : arr->arr_val) {
    LaunchJob job;
    if (parse_job_value(j, job)) out.push_back(std::move(job));
  }
  return true;
}

bool job_is_terminal(std::string_view status) {
  return status == "done" || status == "failed" || status == "cancelled";
}

std::string launch_error_text(int http_status, std::string_view body) {
  const std::string msg = server_error_message(body);
  if (http_status == 503) {
    std::string out = "ComfyUI is down. Start ComfyUI, then launch again.";
    if (!msg.empty()) out += " (" + msg + ")";
    return out;
  }
  if (http_status == 0) {
    return "Control server unreachable" + (msg.empty() ? std::string(".") : ": " + msg);
  }
  if (!msg.empty()) return "HTTP " + std::to_string(http_status) + ": " + msg;
  return "HTTP " + std::to_string(http_status);
}

}  // namespace rp::dashboard::research
