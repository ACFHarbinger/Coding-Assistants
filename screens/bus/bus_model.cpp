#include "bus_model.hpp"

namespace rp::dashboard::bus {

namespace {

Claim parse_claim(const json_lite::Value& v) {
  Claim c;
  c.line = v.int_or("line");
  c.ts = v.string_or("ts");
  c.agent = v.string_or("agent");
  c.agent_label = v.string_or("agent_label");
  c.title = v.string_or("title");
  c.age_minutes = v.opt_int("age_minutes").value_or(-1);
  c.time_known = v.bool_or("time_known", true);
  c.stale = v.bool_or("stale");
  if (const auto* ids = v.find("gpu_slots")) {
    if (ids->is_array()) {
      for (const auto& id : ids->arr_val) {
        if (id.is_number()) c.gpu_slot_ids.push_back(static_cast<int>(id.int_val));
      }
    }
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

}  // namespace rp::dashboard::bus
