// Unit tests for the Qt-free Drafts core (#229).
#include <iostream>
#include <random>
#include <string>

#include "screens/drafts/drafts_model.hpp"

using namespace rp::dashboard::drafts;

namespace {
int failures = 0;
void check(bool cond, const std::string& name) {
  if (!cond) {
    std::cerr << "FAIL: " << name << "\n";
    ++failures;
  }
}
}  // namespace

int main() {
  std::vector<Draft> drafts;
  check(parse_drafts_json(
            R"({"drafts": [
                 {"id": "aa", "title": "Hero shot", "workflow": "wf_a", "asset_id": "hero.1",
                  "prompt": "p1", "seed": 7, "status": "open", "created": "t", "job_id": ""},
                 {"id": "bb", "title": "Villain", "workflow": "wf_b", "asset_id": "",
                  "prompt": "p2", "seed": 9, "status": "accepted", "created": "t", "job_id": "j1"}
               ]})",
            drafts),
        "parse drafts list");
  check(drafts.size() == 2 && drafts[1].job_id == "j1" && drafts[0].seed == 7, "draft fields");

  const std::vector<Draft> all = filter_drafts(drafts, " ");
  check(all.size() == 2, "blank query keeps all");
  check(filter_drafts(drafts, "HERO").size() == 1, "title filter case-insensitive");
  check(filter_drafts(drafts, "wf_b").size() == 1, "workflow filter");
  check(filter_drafts(drafts, "accepted").size() == 1, "status filter");
  check(filter_drafts(drafts, "zz").empty(), "no match");

  const std::string payload = build_create_draft_payload("T", "wf_a", "a.1", "prompt text", 42);
  Draft roundtrip;
  check(parse_draft_json(payload, roundtrip) && roundtrip.title == "T" && roundtrip.seed == 42 &&
            roundtrip.prompt == "prompt text" && roundtrip.asset_id == "a.1",
        "create payload round-trips");

  AssistResult assist;
  check(parse_assist_json(R"({"available": false, "text": "", "error": "no model"})", assist) &&
            !assist.available && assist.error == "no model",
        "parse assist unavailable");
  check(parse_assist_json(R"({"available": true, "text": "better words", "error": ""})", assist) &&
            assist.available && assist.text == "better words",
        "parse assist reply");

  AcceptResult accept;
  check(parse_accept_json(R"({"draft": {"id": "aa", "status": "accepted"}, "job": {"id": "job42"}})",
                          accept) &&
            accept.job_id == "job42" && accept.draft_status == "accepted",
        "parse accept response");

  std::mt19937 rng(1234);
  for (int i = 0; i < 200; ++i) {
    const long long seed = random_seed(rng);
    if (seed < 100000000LL || seed > 999999999LL) {
      check(false, "seed in range");
      break;
    }
  }

  check(!parse_drafts_json("{\"drafts\": 3}", drafts), "reject non-array drafts");

  if (failures == 0) std::cout << "drafts_core_tests OK\n";
  return failures == 0 ? 0 : 1;
}
