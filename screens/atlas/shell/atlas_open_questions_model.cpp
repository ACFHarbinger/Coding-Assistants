#include "dashboard/screens/atlas/shell/atlas_open_questions_model.hpp"

#include <algorithm>
#include <cctype>
#include <cstdint>
#include <tuple>

#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas_shell {

namespace {

using rp::dashboard::atlas_json::JsonParser;
using rp::dashboard::atlas_json::JsonValue;

std::string trim(std::string_view sv) {
  size_t b = 0;
  while (b < sv.size() && std::isspace(static_cast<unsigned char>(sv[b]))) ++b;
  size_t e = sv.size();
  while (e > b && std::isspace(static_cast<unsigned char>(sv[e - 1]))) --e;
  return std::string(sv.substr(b, e - b));
}

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  std::transform(out.begin(), out.end(), out.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return out;
}

std::optional<int64_t> parse_civil_day_number(std::string_view iso) {
  const std::string s = trim(iso);
  if (s.size() < 10 || s[4] != '-' || s[7] != '-') return std::nullopt;
  auto digit = [&](size_t i) -> int {
    return (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i]))) ? (s[i] - '0') : -1;
  };
  for (size_t i : {0, 1, 2, 3, 5, 6, 8, 9}) {
    if (digit(i) < 0) return std::nullopt;
  }
  int y = digit(0) * 1000 + digit(1) * 100 + digit(2) * 10 + digit(3);
  const unsigned m = static_cast<unsigned>(digit(5) * 10 + digit(6));
  const unsigned d = static_cast<unsigned>(digit(8) * 10 + digit(9));
  if (m < 1 || m > 12 || d < 1 || d > 31) return std::nullopt;

  // Howard Hinnant's exact civil-to-days algorithm (Gregorian proleptic calendar).
  y -= (m <= 2) ? 1 : 0;
  const int era = (y >= 0 ? y : y - 399) / 400;
  const unsigned yoe = static_cast<unsigned>(y - era * 400);
  const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return static_cast<int64_t>(era) * 146097 + static_cast<int64_t>(doe) - 719468;
}

std::string question_sort_date(const OpenQuestionEntry& q) {
  return (q.age.has_value() && !q.age->date.empty()) ? q.age->date : std::string("9999");
}

std::string group_sort_date(const OpenQuestionGroup& g) {
  return !g.oldest.empty() ? g.oldest : std::string("9999");
}

}  // namespace

bool parse_lore_open_questions_json(std::string_view json_text, OpenQuestionsReport& out,
                                    std::string* error_out) {
  JsonValue root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "lore open-questions JSON root must be an object";
    return false;
  }

  OpenQuestionsReport parsed;
  parsed.head = root.str_or("head");
  if (const auto* fs = root.get("files_scanned"); fs && fs->is_number()) {
    parsed.files_scanned = fs->as_int(0);
  }
  if (const auto* lo = root.get("lint_ok"); lo && lo->is_bool()) {
    parsed.lint_ok = std::get<bool>(lo->data);
  }
  parsed.lint_error = root.str_or("lint_error");

  if (const auto* counts = root.get("counts"); counts && counts->is_object()) {
    if (const auto* v = counts->get("questions"); v && v->is_number()) {
      parsed.total_questions = v->as_int(0);
    }
    if (const auto* v = counts->get("aged"); v && v->is_number()) {
      parsed.aged_questions = v->as_int(0);
    }
    if (const auto* v = counts->get("lint_gaps"); v && v->is_number()) {
      parsed.lint_gaps = v->as_int(0);
    }
  }

  const auto* groups_val = root.get("groups");
  if (!groups_val || !groups_val->is_array()) {
    if (error_out) *error_out = "lore open-questions payload missing 'groups' array";
    return false;
  }

  int counted_total = 0;
  int counted_aged = 0;
  int counted_lint = 0;

  for (const auto& gv : *groups_val->as_array()) {
    if (!gv.is_object()) continue;
    OpenQuestionGroup g;
    g.id = gv.str_or("id");
    g.label = gv.str_or("label");
    if (g.label.empty()) g.label = g.id;
    g.oldest = gv.str_or("oldest");

    if (const auto* qarr = gv.get("questions"); qarr && qarr->is_array()) {
      for (const auto& qv : *qarr->as_array()) {
        if (!qv.is_object()) continue;
        OpenQuestionEntry q;
        q.file = qv.str_or("file");
        if (const auto* ln = qv.get("line"); ln && ln->is_number()) {
          q.line = ln->as_int(0);
        }
        q.anchor = qv.str_or("anchor");
        q.quote = qv.str_or("quote");
        q.source = qv.str_or("source");

        if (const auto* marr = qv.get("markers"); marr && marr->is_array()) {
          for (const auto& mv : *marr->as_array()) {
            if (mv.is_string() && !mv.as_string().empty()) {
              q.markers.push_back(mv.as_string());
            }
          }
        }
        if (const auto* av = qv.get("age"); av && av->is_object()) {
          OpenQuestionAge age;
          age.commit = av->str_or("commit");
          age.date = av->str_or("date");
          age.subject = av->str_or("subject");
          if (!age.date.empty() || !age.commit.empty()) {
            q.age = std::move(age);
            ++counted_aged;
          }
        }
        if (q.source == "lint") ++counted_lint;
        ++counted_total;
        g.questions.push_back(std::move(q));
      }
    }

    // Enforce oldest-first ordering inside each group (unaged sorted last).
    std::sort(g.questions.begin(), g.questions.end(),
              [](const OpenQuestionEntry& a, const OpenQuestionEntry& b) {
                return std::make_tuple(question_sort_date(a), a.file, a.line) <
                       std::make_tuple(question_sort_date(b), b.file, b.line);
              });

    if (g.oldest.empty()) {
      for (const auto& q : g.questions) {
        if (q.age.has_value() && !q.age->date.empty()) {
          g.oldest = q.age->date;
          break;
        }
      }
    }

    if (!g.id.empty() || !g.questions.empty()) {
      parsed.groups.push_back(std::move(g));
    }
  }

  // Enforce oldest-first group ordering (unaged groups sorted last, then by id).
  std::sort(parsed.groups.begin(), parsed.groups.end(),
            [](const OpenQuestionGroup& a, const OpenQuestionGroup& b) {
              return std::make_tuple(group_sort_date(a), a.id) <
                     std::make_tuple(group_sort_date(b), b.id);
            });

  if (parsed.total_questions == 0 && counted_total > 0) parsed.total_questions = counted_total;
  if (parsed.aged_questions == 0 && counted_aged > 0) parsed.aged_questions = counted_aged;
  if (parsed.lint_gaps == 0 && counted_lint > 0) parsed.lint_gaps = counted_lint;

  out = std::move(parsed);
  return true;
}

std::vector<std::string> split_group_member_ids(std::string_view group_id) {
  const std::string trimmed = trim(group_id);
  if (trimmed.empty() || trimmed.rfind("char:", 0) == 0) return {};
  std::vector<std::string> parts;
  size_t pos = 0;
  while (pos <= trimmed.size()) {
    const size_t plus = trimmed.find('+', pos);
    const std::string token =
        trim(plus == std::string::npos ? trimmed.substr(pos) : trimmed.substr(pos, plus - pos));
    if (!token.empty()) parts.push_back(token);
    if (plus == std::string::npos) break;
    pos = plus + 1;
  }
  return parts;
}

std::string unbriefed_char_group_name(std::string_view group_id) {
  const std::string trimmed = trim(group_id);
  if (trimmed.rfind("char:", 0) == 0) {
    return trim(trimmed.substr(5));
  }
  return {};
}

bool open_question_group_matches_entity(const OpenQuestionGroup& group, std::string_view entity_id,
                                        std::string_view display_name) {
  const std::string eid = to_lower(trim(entity_id));
  const std::string dname = to_lower(trim(display_name));
  if (eid.empty() && dname.empty()) return false;

  if (!eid.empty() && to_lower(group.id) == eid) return true;

  if (!eid.empty()) {
    for (const auto& member : split_group_member_ids(group.id)) {
      if (to_lower(member) == eid) return true;
    }
  }

  const std::string unbriefed = to_lower(unbriefed_char_group_name(group.id));
  if (!unbriefed.empty() && ((!dname.empty() && unbriefed == dname) || (!eid.empty() && unbriefed == eid))) {
    return true;
  }
  if (!dname.empty() && to_lower(group.label) == dname) return true;
  return false;
}

EntityOpenQuestionsSummary summarize_entity_open_questions(const OpenQuestionsReport& report,
                                                           std::string_view entity_id,
                                                           std::string_view display_name,
                                                           std::string_view kind_hint) {
  EntityOpenQuestionsSummary sum;
  const std::string eid = to_lower(trim(entity_id));
  if (eid.empty() && trim(display_name).empty()) return sum;

  for (const auto& g : report.groups) {
    if (open_question_group_matches_entity(g, entity_id, display_name)) {
      if (sum.group_id.empty()) {
        sum.group_id = g.id;
        sum.group_label = g.label;
      }
      sum.count += static_cast<int>(g.questions.size());
      if (!g.oldest.empty() && (sum.oldest_date.empty() || g.oldest < sum.oldest_date)) {
        sum.oldest_date = g.oldest;
      }
    } else if (kind_hint == "building" && !eid.empty()) {
      // Buildings report under their enclosing region in world_map.json; match any
      // question whose enclosing JSON anchor equals this building id.
      for (const auto& q : g.questions) {
        if (to_lower(q.anchor) == eid) {
          if (sum.group_id.empty()) {
            sum.group_id = g.id;
            sum.group_label = g.label;
          }
          ++sum.count;
          if (q.age.has_value() && !q.age->date.empty() &&
              (sum.oldest_date.empty() || q.age->date < sum.oldest_date)) {
            sum.oldest_date = q.age->date;
          }
        }
      }
    }
  }
  return sum;
}

std::optional<int> days_between_iso_dates(std::string_view older_iso, std::string_view ref_iso) {
  const auto older_day = parse_civil_day_number(older_iso);
  const auto ref_day = parse_civil_day_number(ref_iso);
  if (!older_day.has_value() || !ref_day.has_value()) return std::nullopt;
  const int64_t diff = *ref_day - *older_day;
  return static_cast<int>(diff < 0 ? 0 : diff);
}

std::string format_question_age(std::string_view iso_date, std::string_view ref_iso) {
  const auto days = days_between_iso_dates(iso_date, ref_iso);
  if (!days.has_value()) return "?";
  if (*days == 1) return "1 day";
  return std::to_string(*days) + " days";
}

std::string format_inspector_open_questions_summary(const EntityOpenQuestionsSummary& summary,
                                                    std::string_view ref_iso) {
  if (summary.count <= 0) return "Open questions: 0";
  const std::string oldest = format_question_age(summary.oldest_date, ref_iso);
  return "Open questions: " + std::to_string(summary.count) + " (oldest " + oldest + ")";
}

std::string format_marker_label(std::string_view marker) {
  const std::string m = to_lower(trim(marker));
  if (m == "todo-overseer") return "TODO(overseer)";
  if (m == "hypothesis") return "[H]";
  if (m == "question-mark") return "?";
  if (m == "open") return "open";
  if (m == "lint-gap") return "lint-gap";
  return m.empty() ? "?" : m;
}

std::string format_open_questions_fetch_error(int http_status, std::string_view transport_error,
                                              std::string_view response_body) {
  if (http_status == 0) {
    std::string msg = "Control server unreachable while fetching /lore/open-questions";
    if (!transport_error.empty()) msg += " (" + trim(transport_error) + ")";
    return msg + ".";
  }
  std::string detail;
  if (!response_body.empty()) {
    JsonValue body;
    std::string parse_err;
    if (JsonParser(response_body).parse(body, &parse_err) && body.is_object()) {
      detail = body.str_or("error");
      if (detail.empty()) detail = body.str_or("detail");
    }
  }
  std::string msg = "Open questions failed (HTTP " + std::to_string(http_status) + ")";
  if (!detail.empty()) {
    msg += ": " + detail;
  } else if (!transport_error.empty()) {
    msg += ": " + trim(transport_error);
  }
  return msg;
}

}  // namespace rp::dashboard::atlas_shell
