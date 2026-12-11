#include "playtests_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <set>

namespace rp::dashboard::playtests {

namespace {

using json_lite::Value;

std::optional<double> opt_double(const Value& obj, const char* key) {
  const auto* v = obj.find(key);
  if (!v || !v->is_number()) return std::nullopt;
  return v->type == Value::Type::Int ? static_cast<double>(v->int_val) : v->double_val;
}

std::optional<int> opt_score(const Value& obj, const char* key) {
  const auto* v = obj.find(key);
  if (!v || !v->is_number()) return std::nullopt;
  return static_cast<int>(v->type == Value::Type::Int ? v->int_val : std::llround(v->double_val));
}

std::vector<std::pair<std::string, int64_t>> int_map(const Value& obj, const char* key) {
  std::vector<std::pair<std::string, int64_t>> out;
  const auto* m = obj.find(key);
  if (!m || !m->is_object()) return out;
  for (const auto& kv : m->obj_val) {
    if (kv.second.is_number()) out.emplace_back(kv.first, kv.second.int_val);
  }
  return out;
}

std::string lower(std::string s) {
  for (auto& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return s;
}

std::string extension(const std::string& name) {
  const auto dot = name.rfind('.');
  if (dot == std::string::npos) return "";
  return lower(name.substr(dot + 1));
}

bool tag_ok(const std::string& s, std::size_t max_len, bool allow_dot) {
  if (s.empty() || s.size() > max_len) return false;
  for (unsigned char c : s) {
    if (std::isalnum(c) || c == '_' || c == '-') continue;
    if (allow_dot && c == '.') continue;
    return false;
  }
  return true;
}

Value opt_num_value(const std::optional<double>& d) {
  if (!d) return Value::null();
  return Value::number(*d);
}

}  // namespace

bool parse_media_item(const Value& v, MediaItem& out) {
  if (!v.is_object()) return false;
  out = MediaItem{};
  out.id = v.string_or("id");
  if (out.id.empty()) return false;
  out.kind = v.string_or("kind", "image");
  out.filename = v.string_or("filename");
  out.content_type = v.string_or("content_type");
  out.bytes = v.int_or("bytes");
  out.caption = v.string_or("caption");
  out.timestamp_s = opt_double(v, "timestamp_s");
  out.thumb = v.string_or("thumb");
  out.duration_s = opt_double(v, "duration_s");
  return true;
}

bool parse_telemetry_summary(const Value& v, TelemetrySummary& out) {
  out = TelemetrySummary{};
  if (!v.is_object()) return false;
  out.present = true;
  out.run_id = v.string_or("run_id");
  out.deck_id = v.string_or("deck_id");
  out.rules_build = v.string_or("rules_build");
  out.events = v.int_or("events");
  out.malformed_lines = v.int_or("malformed_lines");
  out.fights = v.int_or("fights");
  out.wins = v.int_or("wins");
  out.losses = v.int_or("losses");
  out.cards_played = v.int_or("cards_played");
  out.stance_changes = v.int_or("stance_changes");
  out.turns_total = v.int_or("turns_total");
  out.run_finished = v.bool_or("run_finished");
  if (const auto* w = v.find("run_won"); w && w->is_bool()) out.run_won = w->bool_val;
  out.fights_completed = v.int_or("fights_completed");
  out.run_length_s = opt_double(v, "run_length_s");
  out.meter_bands = int_map(v, "meter_bands");
  out.cards_by_id = int_map(v, "cards_by_id");
  std::sort(out.cards_by_id.begin(), out.cards_by_id.end(),
            [](const auto& a, const auto& b) { return a.second > b.second; });
  return true;
}

bool parse_telemetry_item(const Value& v, TelemetryItem& out) {
  if (!v.is_object()) return false;
  out = TelemetryItem{};
  out.id = v.string_or("id");
  if (out.id.empty()) return false;
  out.filename = v.string_or("filename");
  out.run_id = v.string_or("run_id");
  out.imported_at = v.string_or("imported_at");
  out.bytes = v.int_or("bytes");
  if (const auto* s = v.find("summary")) parse_telemetry_summary(*s, out.summary);
  return true;
}

bool parse_session(const Value& root, Session& out) {
  if (!root.is_object()) return false;
  out = Session{};
  out.id = root.string_or("id");
  if (out.id.empty()) return false;
  out.created_at = root.string_or("created_at");
  out.updated_at = root.string_or("updated_at");
  out.status = root.string_or("status", "draft");
  if (const auto* b = root.find("build"); b && b->is_object()) {
    out.build_commit = b->string_or("commit");
    out.build_version = b->string_or("version");
  }
  out.platform = root.string_or("platform");
  out.tester = root.string_or("tester");
  out.prototype = root.string_or("prototype");
  out.duration_s = opt_double(root, "duration_s");
  out.notes = root.string_or("notes");
  if (const auto* sc = root.find("scores"); sc && sc->is_object()) {
    for (int i = 0; i < kScoreCount; ++i) out.scores[i] = opt_score(*sc, kScoreNames[i]);
  }
  if (const auto* cs = root.find("custom_scores"); cs && cs->is_array()) {
    for (const auto& c : cs->arr_val) {
      if (!c.is_object()) continue;
      CustomScore row;
      row.name = c.string_or("name");
      row.value = opt_score(c, "value").value_or(5);
      row.comment = c.string_or("comment");
      out.custom_scores.push_back(row);
    }
  }
  if (const auto* m = root.find("media"); m && m->is_array()) {
    for (const auto& item : m->arr_val) {
      MediaItem mi;
      if (parse_media_item(item, mi)) out.media.push_back(mi);
    }
  }
  if (const auto* t = root.find("telemetry"); t && t->is_array()) {
    for (const auto& item : t->arr_val) {
      TelemetryItem ti;
      if (parse_telemetry_item(item, ti)) out.telemetry.push_back(ti);
    }
  }
  return true;
}

bool parse_session_list(const Value& root, SessionList& out) {
  out = SessionList{};
  if (!root.is_object()) return false;
  const auto* arr = root.find("sessions");
  if (!arr || !arr->is_array()) return false;
  for (const auto& s : arr->arr_val) {
    if (!s.is_object()) continue;
    SessionRow r;
    r.id = s.string_or("id");
    if (r.id.empty()) continue;
    r.created_at = s.string_or("created_at");
    if (const auto* b = s.find("build")) {
      if (b->is_object()) {
        r.build = build_label(b->string_or("commit"), b->string_or("version"));
      } else if (b->is_string()) {
        r.build = b->str_val;
      }
    }
    r.platform = s.string_or("platform");
    r.tester = s.string_or("tester");
    r.prototype = s.string_or("prototype");
    r.duration_s = opt_double(s, "duration_s");
    r.status = s.string_or("status");
    r.score_avg = opt_double(s, "score_avg");
    r.media_count = s.int_or("media_count");
    r.telemetry_count = s.int_or("telemetry_count");
    out.sessions.push_back(r);
  }
  out.total = root.int_or("total", static_cast<int64_t>(out.sessions.size()));
  return true;
}

bool parse_candidates(const Value& root, CandidateList& out) {
  out = CandidateList{};
  if (!root.is_object()) return false;
  out.folder = root.string_or("folder");
  const auto* arr = root.find("runs");
  if (!arr || !arr->is_array()) return false;
  for (const auto& r : arr->arr_val) {
    if (!r.is_object()) continue;
    Candidate c;
    c.path_name = r.string_or("path_name");
    c.run_id = r.string_or("run_id");
    c.bytes = r.int_or("bytes");
    c.mtime = opt_double(r, "mtime").value_or(0.0);
    out.runs.push_back(c);
  }
  return true;
}

bool parse_compare(const Value& root, std::vector<CompareGroup>& out) {
  out.clear();
  if (!root.is_object()) return false;
  const auto* arr = root.find("groups");
  if (!arr || !arr->is_array()) return false;
  for (const auto& g : arr->arr_val) {
    if (!g.is_object()) continue;
    CompareGroup cg;
    cg.key = g.string_or("key");
    cg.n = g.int_or("n", g.int_or("sessions"));
    cg.first_at = g.string_or("first_at");
    cg.last_at = g.string_or("last_at");
    if (const auto* m = g.find("mean"); m && m->is_object()) {
      for (const auto& kv : m->obj_val) {
        if (kv.second.is_number()) {
          cg.mean.emplace_back(kv.first, kv.second.type == Value::Type::Int
                                             ? static_cast<double>(kv.second.int_val)
                                             : kv.second.double_val);
        }
      }
    }
    out.push_back(cg);
  }
  return true;
}

std::string validate_session(const Session& s) {
  if (s.status != "draft" && s.status != "final") return "status must be draft or final";
  if (!s.tester.empty() && !tag_ok(s.tester, 32, true))
    return "tester handle: 1-32 chars of letters, digits, _ . -";
  if (!s.prototype.empty() && !tag_ok(s.prototype, 16, false))
    return "prototype tag: 1-16 chars of letters, digits, _ -";
  if (s.duration_s && *s.duration_s < 0) return "duration must not be negative";
  if (s.notes.size() > kMaxNotesChars) return "notes exceed 100000 characters";
  for (const auto& sc : s.scores) {
    if (sc && (*sc < 1 || *sc > 10)) return "scores must be 1-10";
  }
  for (const auto& c : s.custom_scores) {
    if (c.name.empty() || c.name.size() > 40) return "custom score name: 1-40 characters";
    if (c.value < 1 || c.value > 10) return "custom score value must be 1-10";
    if (c.comment.size() > 500) return "custom score comment exceeds 500 characters";
  }
  return "";
}

Value build_session_payload(const Session& s) {
  std::vector<std::pair<std::string, Value>> scores;
  for (int i = 0; i < kScoreCount; ++i) {
    scores.emplace_back(kScoreNames[i],
                        s.scores[i] ? Value::integer(*s.scores[i]) : Value::null());
  }
  std::vector<Value> customs;
  for (const auto& c : s.custom_scores) {
    std::vector<std::pair<std::string, Value>> f = {
        {"name", Value::string(c.name)}, {"value", Value::integer(c.value)}};
    if (!c.comment.empty()) f.emplace_back("comment", Value::string(c.comment));
    customs.push_back(Value::object(std::move(f)));
  }
  return Value::object({
      {"status", Value::string(s.status)},
      {"build", Value::object({{"commit", Value::string(s.build_commit)},
                               {"version", Value::string(s.build_version)}})},
      {"platform", Value::string(s.platform)},
      {"tester", Value::string(s.tester)},
      {"prototype", Value::string(s.prototype)},
      {"duration_s", opt_num_value(s.duration_s)},
      {"notes", Value::string(s.notes)},
      {"scores", Value::object(std::move(scores))},
      {"custom_scores", Value::array(std::move(customs))},
  });
}

Value build_media_patch(const std::string& caption, std::optional<double> timestamp_s) {
  return Value::object({{"caption", Value::string(caption)},
                        {"timestamp_s", opt_num_value(timestamp_s)}});
}

std::string percent_encode(const std::string& s) {
  static const char* hex = "0123456789ABCDEF";
  std::string out;
  for (unsigned char c : s) {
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

std::string build_list_path(const ListFilter& f) {
  std::string q;
  auto add = [&q](const char* k, const std::string& v) {
    if (v.empty()) return;
    q += q.empty() ? "?" : "&";
    q += k;
    q += "=";
    q += percent_encode(v);
  };
  add("build", f.build);
  add("prototype", f.prototype);
  add("tester", f.tester);
  add("status", f.status);
  add("q", f.q);
  add("sort", f.sort == "score" ? "score" : "date");
  add("order", f.order == "asc" ? "asc" : "desc");
  add("limit", std::to_string(f.limit));
  if (f.offset > 0) add("offset", std::to_string(f.offset));
  return "/playtests/sessions" + q;
}

std::string build_compare_path(const std::string& group, const std::string& metric) {
  return "/playtests/compare?group=" + percent_encode(group == "prototype" ? "prototype" : "build") +
         "&metric=" + percent_encode(metric_valid(metric) ? metric : "avg");
}

std::string session_path(const std::string& id) { return "/playtests/sessions/" + id; }

std::string media_path(const std::string& sid, const std::string& mid, bool thumb) {
  std::string p = session_path(sid) + "/media";
  if (!mid.empty()) p += "/" + mid;
  if (thumb) p += "?thumb=1";
  return p;
}

std::string telemetry_path(const std::string& sid, const std::string& tid, bool summary) {
  std::string p = session_path(sid) + "/telemetry";
  if (!tid.empty()) p += "/" + tid;
  if (summary) p += "/summary";
  return p;
}

bool is_jsonl_name(const std::string& filename) {
  const auto e = extension(filename);
  return e == "jsonl" || e == "ndjson";
}

UploadCheck check_upload(const std::string& filename, int64_t size_bytes, const std::string& head) {
  UploadCheck r;
  const auto ext = extension(filename);
  int64_t limit = 0;
  std::string sniff;
  if (ext == "png" || ext == "jpg" || ext == "jpeg" || ext == "webp") {
    r.kind = "image";
    limit = kMaxImageBytes;
    sniff = ext == "png" ? "png" : (ext == "webp" ? "webp" : "jpg");
  } else if (ext == "mp4" || ext == "webm") {
    r.kind = "video";
    limit = kMaxVideoBytes;
    sniff = ext;
  } else {
    r.error = "unsupported type (allowed: png, jpg, webp up to 25 MB; mp4, webm up to 200 MB)";
    r.kind.clear();
    return r;
  }
  if (size_bytes <= 0) {
    r.error = "file is empty";
    return r;
  }
  if (size_bytes > limit) {
    r.error = "file is " + format_bytes(size_bytes) + ", limit for " + r.kind + "s is " +
              format_bytes(limit);
    return r;
  }
  if (!head.empty()) {
    bool match = false;
    if (sniff == "png") {
      match = head.compare(0, 8, "\x89PNG\r\n\x1a\n") == 0;
    } else if (sniff == "jpg") {
      match = head.size() >= 3 && head.compare(0, 3, "\xFF\xD8\xFF") == 0;
    } else if (sniff == "webp") {
      match = head.size() >= 12 && head.compare(0, 4, "RIFF") == 0 && head.compare(8, 4, "WEBP") == 0;
    } else if (sniff == "mp4") {
      match = head.size() >= 8 && head.compare(4, 4, "ftyp") == 0;
    } else if (sniff == "webm") {
      match = head.size() >= 4 && head.compare(0, 4, "\x1A\x45\xDF\xA3") == 0;
    }
    if (!match) {
      r.error = "file content does not look like ." + ext;
      return r;
    }
  }
  r.ok = true;
  return r;
}

std::string format_bytes(int64_t bytes) {
  char buf[48];
  if (bytes >= 1024LL * 1024) {
    std::snprintf(buf, sizeof buf, "%.1f MB", static_cast<double>(bytes) / (1024.0 * 1024.0));
  } else if (bytes >= 1024) {
    std::snprintf(buf, sizeof buf, "%.1f KB", static_cast<double>(bytes) / 1024.0);
  } else {
    std::snprintf(buf, sizeof buf, "%lld B", static_cast<long long>(bytes));
  }
  return buf;
}

std::string format_duration(std::optional<double> seconds) {
  if (!seconds || *seconds < 0) return "-";
  const auto total = static_cast<int64_t>(std::llround(*seconds));
  char buf[48];
  if (total >= 3600) {
    std::snprintf(buf, sizeof buf, "%lld:%02lld:%02lld", static_cast<long long>(total / 3600),
                  static_cast<long long>((total / 60) % 60), static_cast<long long>(total % 60));
  } else {
    std::snprintf(buf, sizeof buf, "%lld:%02lld", static_cast<long long>(total / 60),
                  static_cast<long long>(total % 60));
  }
  return buf;
}

std::string format_score(std::optional<double> v) {
  if (!v) return "-";
  char buf[32];
  std::snprintf(buf, sizeof buf, "%.1f", *v);
  return buf;
}

std::string build_label(const std::string& commit, const std::string& version) {
  const std::string c = commit.size() > 10 ? commit.substr(0, 10) : commit;
  if (c.empty()) return version;
  if (version.empty()) return c;
  return version + " (" + c + ")";
}

std::optional<double> score_average(const Session& s) {
  double sum = 0;
  int n = 0;
  for (const auto& v : s.scores) {
    if (v) {
      sum += *v;
      ++n;
    }
  }
  if (n == 0) return std::nullopt;
  return sum / n;
}

std::vector<std::pair<std::string, std::string>> summary_rows(const TelemetrySummary& s) {
  std::vector<std::pair<std::string, std::string>> rows;
  if (!s.present) return rows;
  auto n = [](int64_t v) { return std::to_string(v); };
  rows.emplace_back("Run id", s.run_id.empty() ? "-" : s.run_id);
  rows.emplace_back("Events", n(s.events) + (s.malformed_lines > 0
                                               ? " (" + n(s.malformed_lines) + " malformed)"
                                               : ""));
  rows.emplace_back("Fights", n(s.fights));
  rows.emplace_back("Wins / losses", n(s.wins) + " / " + n(s.losses));
  if (s.wins + s.losses > 0) {
    char buf[32];
    std::snprintf(buf, sizeof buf, "%.0f%%", 100.0 * static_cast<double>(s.wins) /
                                                 static_cast<double>(s.wins + s.losses));
    rows.emplace_back("Win rate", buf);
  }
  rows.emplace_back("Cards played", n(s.cards_played));
  rows.emplace_back("Stance changes", n(s.stance_changes));
  rows.emplace_back("Turns", n(s.turns_total));
  std::string bands;
  for (const auto& b : s.meter_bands) {
    if (!bands.empty()) bands += ", ";
    bands += b.first + ": " + n(b.second);
  }
  rows.emplace_back("Meter bands", bands.empty() ? "-" : bands);
  rows.emplace_back("Run length", format_duration(s.run_length_s));
  std::string outcome = s.run_finished ? (s.run_won ? (*s.run_won ? "won" : "lost") : "finished")
                                       : "unfinished";
  rows.emplace_back("Outcome", outcome);
  return rows;
}

bool metric_valid(const std::string& metric) {
  if (metric == "avg") return true;
  for (const char* n : kScoreNames) {
    if (metric == n) return true;
  }
  return false;
}

std::vector<ChartPoint> chart_points(const std::vector<CompareGroup>& groups,
                                     const std::string& metric) {
  std::vector<const CompareGroup*> order;
  for (const auto& g : groups) order.push_back(&g);
  std::stable_sort(order.begin(), order.end(), [](const CompareGroup* a, const CompareGroup* b) {
    return a->first_at < b->first_at;  // ISO timestamps sort lexically
  });
  std::vector<ChartPoint> pts;
  for (const auto* g : order) {
    for (const auto& kv : g->mean) {
      if (kv.first == metric) {
        pts.push_back({g->key.empty() ? "(none)" : g->key, kv.second, g->n});
        break;
      }
    }
  }
  return pts;
}

}  // namespace rp::dashboard::playtests
