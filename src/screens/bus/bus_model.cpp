#include "bus_model.hpp"

#include <cstddef>

namespace rp::dashboard::bus {

namespace {

void parse_int_array(const json_lite::Value* arr, std::vector<int>& out) {
  if (!arr || !arr->is_array()) return;
  for (const auto& id : arr->arr_val) {
    if (id.is_number()) out.push_back(static_cast<int>(id.int_val));
  }
}

void parse_string_array(const json_lite::Value* arr, std::vector<std::string>& out) {
  if (!arr || !arr->is_array()) return;
  for (const auto& v : arr->arr_val) {
    if (v.is_string()) out.push_back(v.str_val);
  }
}

Claim parse_claim(const json_lite::Value& v) {
  Claim c;
  c.id = v.string_or("id");
  c.line = v.int_or("line");
  c.ts = v.string_or("ts");
  c.agent = v.string_or("agent");
  c.agent_label = v.string_or("agent_label");
  c.title = v.string_or("title");
  c.task = v.string_or("task");
  c.age_minutes = v.opt_int("age_minutes").value_or(-1);
  c.time_known = v.bool_or("time_known", true);
  c.stale = v.bool_or("stale");
  parse_string_array(v.find("files"), c.files);
  // Support both legacy Markdown key ("gpu_slots") and JSONL key ("gpu_slot_ids").
  if (const auto* ids = v.find("gpu_slots")) {
    parse_int_array(ids, c.gpu_slot_ids);
  } else if (const auto* ids_jsonl = v.find("gpu_slot_ids")) {
    parse_int_array(ids_jsonl, c.gpu_slot_ids);
  }
  return c;
}

void parse_claims(const json_lite::Value& root, const char* key, std::vector<Claim>& out) {
  const auto* arr = root.find(key);
  if (!arr || !arr->is_array()) return;
  for (const auto& v : arr->arr_val) {
    if (v.is_object()) out.push_back(parse_claim(v));
  }
}

}  // namespace

bool parse_report(const json_lite::Value& root, Report& out) {
  if (!root.is_object() || !root.find("open_claims")) return false;
  out = Report{};
  out.bus_path_name = root.string_or("bus_path_name");
  out.posts = root.int_or("posts");
  out.stale_after_minutes = root.int_or("stale_after_minutes", 120);
  parse_claims(root, "open_claims", out.open_claims);
  parse_claims(root, "stale", out.stale);
  if (const auto* gpu = root.find("gpu_slots")) {
    if (gpu->is_array()) {
      for (const auto& v : gpu->arr_val) {
        if (!v.is_object()) continue;
        GpuSlot s;
        s.slot = static_cast<int>(v.int_or("slot"));
        s.held = v.string_or("state") == "held";
        s.holder = v.string_or("holder");
        s.since = v.string_or("since");
        s.title = v.string_or("title");
        s.age_minutes = v.opt_int("age_minutes").value_or(-1);
        s.stale = v.bool_or("stale");
        out.gpu_slots.push_back(s);
      }
    }
  }
  return true;
}

bool parse_board_report(const json_lite::Value& root, BoardReport& out) {
  if (!root.is_object()) return false;
  const auto* arr = root.find("board");
  if (!arr || !arr->is_array()) return false;
  out = BoardReport{};
  out.bus_path_name = root.string_or("bus_path_name");
  out.posts = root.int_or("posts");
  for (const auto& v : arr->arr_val) {
    if (!v.is_object()) continue;
    BoardItem item;
    item.task = v.string_or("task");
    item.title = v.string_or("title");
    item.status = v.string_or("status", "open");
    item.assignee = v.string_or("assignee");
    item.from = v.string_or("from");
    item.updated_at = v.string_or("updated_at");
    item.last_event_id = v.string_or("last_event_id");
    if (const auto* refs = v.find("refs")) {
      if (refs->is_object()) {
        item.branch = refs->string_or("branch");
      }
    }
    out.items.push_back(std::move(item));
  }
  return true;
}

bool parse_questions_report(const json_lite::Value& root, QuestionsReport& out) {
  if (!root.is_object()) return false;
  const auto* arr = root.find("questions");
  if (!arr || !arr->is_array()) return false;
  out = QuestionsReport{};
  out.bus_path_name = root.string_or("bus_path_name");
  out.posts = root.int_or("posts");
  out.all_count = root.int_or("all_count", static_cast<int64_t>(arr->arr_val.size()));
  out.waiting_count = root.int_or("waiting_count", -1);
  int64_t computed_waiting = 0;
  for (const auto& v : arr->arr_val) {
    if (!v.is_object()) continue;
    Question q;
    q.id = v.string_or("id");
    q.ts = v.string_or("ts");
    q.from = v.string_or("from");
    q.task = v.string_or("task");
    q.title = v.string_or("title");
    q.body = v.string_or("body");
    q.answered = v.bool_or("answered");
    if (!q.answered) ++computed_waiting;
    if (const auto* opts = v.find("options")) {
      if (opts->is_array()) {
        for (const auto& o : opts->arr_val) {
          if (!o.is_object()) continue;
          QuestionOption opt;
          opt.key = o.string_or("key");
          opt.label = o.string_or("label");
          if (!opt.key.empty() || !opt.label.empty()) q.options.push_back(std::move(opt));
        }
      }
    }
    if (const auto* ans = v.find("answers")) {
      if (ans->is_array()) {
        for (const auto& a : ans->arr_val) {
          if (!a.is_object()) continue;
          QuestionAnswer qa;
          qa.id = a.string_or("id");
          qa.ts = a.string_or("ts");
          qa.from = a.string_or("from");
          qa.body = a.string_or("body");
          q.answers.push_back(std::move(qa));
        }
      }
    }
    out.questions.push_back(std::move(q));
  }
  if (out.waiting_count < 0) out.waiting_count = computed_waiting;
  return true;
}

bool parse_feed_report(const json_lite::Value& root, FeedReport& out) {
  if (!root.is_object()) return false;
  const auto* arr = root.find("events");
  if (!arr || !arr->is_array()) return false;
  out = FeedReport{};
  out.bus_path_name = root.string_or("bus_path_name");
  out.posts = root.int_or("posts");
  for (const auto& v : arr->arr_val) {
    if (!v.is_object()) continue;
    FeedEvent ev;
    ev.id = v.string_or("id");
    ev.line = v.int_or("line");
    ev.when = v.string_or("when");
    if (ev.when.empty()) ev.when = v.string_or("ts");
    ev.agent = v.string_or("agent");
    if (ev.agent.empty()) ev.agent = v.string_or("from");
    ev.kind = v.string_or("kind");
    if (ev.kind.empty()) ev.kind = v.string_or("type");
    ev.task = v.string_or("task");
    ev.status = v.string_or("status");
    ev.title = v.string_or("title");
    ev.body = v.string_or("body");
    ev.time_known = v.bool_or("time_known", true);
    out.events.push_back(std::move(ev));
  }
  return true;
}

std::string format_age(int64_t minutes) {
  if (minutes < 0) return "?";
  if (minutes < 60) return std::to_string(minutes) + "m";
  const int64_t m = minutes % 60;
  return std::to_string(minutes / 60) + "h" + (m < 10 ? "0" : "") + std::to_string(m);
}

std::string slot_line(const GpuSlot& slot) {
  std::string s = "slot " + std::to_string(slot.slot) + ": ";
  if (!slot.held) return s + "free";
  s += "held by " + (slot.holder.empty() ? std::string("?") : slot.holder);
  if (!slot.since.empty()) {
    std::string when = slot.since;
    const auto t = when.find('T');
    if (t != std::string::npos) when[t] = ' ';
    s += " since " + when;
  }
  s += " (" + format_age(slot.age_minutes) + ")";
  if (slot.stale) s += " STALE";
  if (!slot.title.empty()) s += " - " + slot.title;
  return s;
}

std::string slots_text(const std::vector<int>& ids) {
  if (ids.empty()) return "";
  std::string s = "slot ";
  for (size_t i = 0; i < ids.size(); ++i) {
    if (i) s += ", ";
    s += std::to_string(ids[i]);
  }
  return s;
}

std::string summary_line(const Report& report) {
  size_t held = 0;
  for (const auto& s : report.gpu_slots) held += s.held ? 1 : 0;
  const size_t n = report.open_claims.size();
  return std::to_string(n) + (n == 1 ? " open claim, " : " open claims, ") +
         std::to_string(report.stale.size()) + " stale; GPU: " + std::to_string(held) + " held, " +
         std::to_string(report.gpu_slots.size() - held) + " free";
}

std::string board_summary_line(const BoardReport& board) {
  size_t open_n = 0;
  size_t prog_n = 0;
  size_t blocked_n = 0;
  size_t review_n = 0;
  size_t done_n = 0;
  for (const auto& item : board.items) {
    if (item.status == "open") {
      ++open_n;
    } else if (item.status == "in_progress") {
      ++prog_n;
    } else if (item.status == "blocked") {
      ++blocked_n;
    } else if (item.status == "review") {
      ++review_n;
    } else if (item.status == "done") {
      ++done_n;
    }
  }
  const size_t total = board.items.size();
  std::string out = std::to_string(total) + (total == 1 ? " task" : " tasks");
  if (total == 0) return out;
  std::vector<std::string> parts;
  if (open_n) parts.push_back(std::to_string(open_n) + " open");
  if (prog_n) parts.push_back(std::to_string(prog_n) + " in_progress");
  if (blocked_n) parts.push_back(std::to_string(blocked_n) + " blocked");
  if (review_n) parts.push_back(std::to_string(review_n) + " review");
  if (done_n) parts.push_back(std::to_string(done_n) + " done");
  if (parts.empty()) return out;
  out += " (";
  for (size_t i = 0; i < parts.size(); ++i) {
    if (i) out += ", ";
    out += parts[i];
  }
  out += ")";
  return out;
}

std::string questions_summary_line(const QuestionsReport& report) {
  return std::to_string(report.waiting_count) + " waiting on Cross (" +
         std::to_string(report.all_count) + " total)";
}

std::string feed_summary_line(const FeedReport& feed) {
  const size_t n = feed.events.size();
  return std::to_string(n) + (n == 1 ? " event" : " events");
}

}  // namespace rp::dashboard::bus
