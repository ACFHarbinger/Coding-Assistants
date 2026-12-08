#include "overview_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::overview {

namespace {

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  for (char& c : out) {
    c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  }
  return out;
}

}  // namespace

bool parse_overview_json(std::string_view json, OverviewData& out, std::string* error_out) {
  json_lite::Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) {
    if (error_out) *error_out = "Invalid JSON object for /overview";
    return false;
  }

  out = OverviewData{};
  if (const auto* jobs = root.find("jobs"); jobs && jobs->is_object()) {
    out.jobs.pending = static_cast<int>(jobs->int_or("pending", 0));
    out.jobs.ready_for_batch = static_cast<int>(jobs->int_or("ready_for_batch", 0));
    out.jobs.kept = static_cast<int>(jobs->int_or("kept", 0));
    out.jobs.rejected = static_cast<int>(jobs->int_or("rejected", 0));
  }
  out.sets = static_cast<int>(root.int_or("sets", 0));
  out.drafts = static_cast<int>(root.int_or("drafts", 0));
  out.prompts = static_cast<int>(root.int_or("prompts", 0));
  out.models_root = root.string_or("models_root");

  if (const auto* wfs = root.find("workflows"); wfs && wfs->is_array()) {
    for (const auto& w : wfs->arr_val) {
      if (w.is_string()) out.workflows.push_back(w.str_val);
    }
  }

  if (const auto* pipe = root.find("pipeline"); pipe && pipe->is_array()) {
    for (const auto& step_v : pipe->arr_val) {
      if (!step_v.is_object()) continue;
      PipelineStep step;
      step.id = step_v.string_or("id");
      step.label = step_v.string_or("label");
      step.state = step_v.string_or("state");
      step.detail = step_v.string_or("detail");
      out.pipeline.push_back(std::move(step));
    }
  }
  return true;
}

BadgeTone classify_step_badge(std::string_view state) {
  const std::string s = to_lower(state);
  if (s.find("ok") != std::string::npos || s.find("ready") != std::string::npos ||
      s.find("pass") != std::string::npos || s.find("present") != std::string::npos ||
      s.find("kept") != std::string::npos) {
    return BadgeTone::Ok;
  }
  if (s.find("warn") != std::string::npos || s.find("pending") != std::string::npos ||
      s.find("wait") != std::string::npos || s.find("partial") != std::string::npos ||
      s.find("attention") != std::string::npos) {
    return BadgeTone::Warn;
  }
  if (s.find("err") != std::string::npos || s.find("fail") != std::string::npos ||
      s.find("missing") != std::string::npos) {
    return BadgeTone::Error;
  }
  return BadgeTone::Accent;
}

std::string badge_tone_name(BadgeTone tone) {
  switch (tone) {
    case BadgeTone::Ok: return "ok";
    case BadgeTone::Warn: return "warn";
    case BadgeTone::Error: return "error";
    case BadgeTone::Accent: return "accent";
  }
  return "accent";
}

int compute_job_pct(int value, int total) {
  if (total <= 0 || value <= 0) return 0;
  return std::clamp(
      static_cast<int>(std::llround((static_cast<double>(value) / static_cast<double>(total)) * 100.0)),
      0, 100);
}

std::vector<QuickJump> default_quick_jumps() {
  return {
      {"Tasks", "#/tasks"},
      {"Review", "#/review"},
      {"Extract", "#/extract"},
      {"Stitch", "#/stitch"},
      {"Job Queue", "#/jobs"},
      {"Library", "#/library"},
      {"Atlas", "#/atlas"},
      {"Workbench", "#/workbench"},
  };
}

std::string home_keyboard_hint() {
  return "Ctrl+K command palette · F1 shortcuts · Esc close task tray · Alt+Left/Right next screen";
}

}  // namespace rp::dashboard::overview
