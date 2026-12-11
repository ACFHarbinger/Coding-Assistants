#include <cstdlib>
#include <iostream>

#include "screens/overview/overview_model.hpp"

using namespace rp::dashboard::overview;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main() {
  const std::string payload = R"json({
    "jobs": {"pending": 2, "ready_for_batch": 1, "kept": 5, "rejected": 2},
    "sets": 4,
    "drafts": 3,
    "prompts": 12,
    "workflows": ["character_lock.v1", "portrait_sheet.v1"],
    "models_root": "/tmp/models",
    "pipeline": [
      {"id": "style", "label": "Style block", "state": "ready", "detail": "T0 prefix"},
      {"id": "models", "label": "Model lock", "state": "partial", "detail": "2 of 4 files"},
      {"id": "missing_step", "label": "Missing", "state": "missing", "detail": "none"}
    ]
  })json";

  OverviewData data;
  expect(parse_overview_json(payload, data), "parse /overview JSON");
  expect(data.jobs.total() == 10, "total jobs == 10");
  expect(data.sets == 4 && data.drafts == 3 && data.prompts == 12, "counts match");
  expect(data.workflows.size() == 2, "2 workflows");
  expect(data.pipeline.size() == 3, "3 pipeline steps");

  expect(classify_step_badge("ready") == BadgeTone::Ok, "ready -> Ok");
  expect(classify_step_badge("partial") == BadgeTone::Warn, "partial -> Warn");
  expect(classify_step_badge("attention") == BadgeTone::Warn, "attention -> Warn");
  expect(classify_step_badge("missing") == BadgeTone::Error, "missing -> Error");
  expect(classify_step_badge("custom") == BadgeTone::Accent, "custom -> Accent");

  expect(compute_job_pct(5, 10) == 50, "50%");
  expect(compute_job_pct(0, 0) == 0, "0/0 -> 0%");
  expect(default_quick_jumps().size() >= 8, "home strip has at least 8 jumps");
  expect(home_keyboard_hint().find("Ctrl+K") != std::string::npos, "home keyboard hint names Ctrl+K");
  expect(home_keyboard_hint().find("Esc") != std::string::npos, "home keyboard hint names Esc");
  expect(home_keyboard_hint().find("Ctrl+[ / Ctrl+] previous/next screen") != std::string::npos,
         "home keyboard hint names the keys that change screen");
  expect(home_keyboard_hint().find("Alt+Left") == std::string::npos,
         "Alt+Left/Right are history back and forward, not next screen");

  std::cout << "overview_core_tests: ALL PASS\n";
  return 0;
}
