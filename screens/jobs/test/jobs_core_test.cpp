#include <cstdlib>
#include <iostream>

#include "jobs_model.hpp"
#include "json_lite.hpp"

using namespace rp::dashboard::jobs;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main() {
  std::vector<std::string> wfs;
  expect(parse_workflows_json(R"({"workflows":["character_lock.v1","portrait.v1"]})", wfs) &&
             wfs.size() == 2 && wfs[0] == "character_lock.v1",
         "parse /workflows");

  const std::string jobs_json = R"json({
    "jobs": [
      {
        "id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "workflow": "character_lock.v1",
        "prompt": "charlotte anime portrait",
        "seed": 42,
        "asset_id": "char.charlotte.idle",
        "status": "pending",
        "created": "2026-11-25T12:00:00Z",
        "note": "",
        "edits": [],
        "has_image": false,
        "overseer_rating": null
      },
      {
        "id": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        "workflow": "portrait.v1",
        "prompt": "scarlett duel stance",
        "seed": 99,
        "asset_id": "char.scarlett.duel",
        "status": "kept",
        "created": "2026-11-25T11:00:00Z",
        "note": "clean hands",
        "edits": [{"rotate": 90}],
        "width": 512,
        "height": 768,
        "image_sha256": "0123456789abcdef0123456789abcdef",
        "has_image": true,
        "overseer_rating": 5,
        "comfy": {"reachable": false, "batch_command": "python3 run_batch.py"}
      }
    ]
  })json";

  std::vector<JobRecord> jobs;
  expect(parse_jobs_list_json(jobs_json, jobs) && jobs.size() == 2, "parse 2 jobs");
  expect(jobs[0].short_id() == "aaaaaaaa", "short_id");
  expect(jobs[1].edit_count == 1 && jobs[1].overseer_rating == 5 && jobs[1].comfy.has_value(),
         "parsed edits, rating, comfy");

  expect(filter_jobs(jobs, JobFilter::All, "").size() == 2, "filter all");
  expect(filter_jobs(jobs, JobFilter::Kept, "").size() == 1, "filter kept");
  expect(filter_jobs(jobs, JobFilter::Pending, "charlotte").size() == 1, "filter query hit");
  expect(filter_jobs(jobs, JobFilter::Rejected, "").empty(), "filter rejected empty");

  expect(classify_job_status("kept") == StatusTone::Ok, "kept -> Ok");
  expect(classify_job_status("rejected") == StatusTone::Error, "rejected -> Error");
  expect(classify_job_status("pending") == StatusTone::Warn, "pending -> Warn");

  // Payload builders.
  rp::dashboard::json_lite::Value v;
  expect(rp::dashboard::json_lite::parse(build_create_job_payload("wf", "prompt", 7, ""), v) &&
             v.find("asset_id") == nullptr,
         "empty asset_id omitted");
  expect(rp::dashboard::json_lite::parse(build_create_job_payload("wf", "prompt", 7, "card.1"), v) &&
             v.string_or("asset_id") == "card.1",
         "non-empty asset_id included");
  expect(rp::dashboard::json_lite::parse(build_rating_payload(99, "great"), v) &&
             v.int_or("overseer_rating") == 5,
         "rating clamped to 5");
  expect(rp::dashboard::json_lite::parse(build_decision_payload("keep", "ok"), v) &&
             v.string_or("decision") == "keep",
         "decision payload");

  CropEditParams ep;
  ep.x = 10;
  ep.y = 20;
  ep.w = 100;
  ep.h = 200;
  ep.rotate = 90;
  expect(rp::dashboard::json_lite::parse(build_edit_job_payload(ep), v) &&
             v.int_or("w") == 100 && v.int_or("rotate") == 90,
         "edit payload");

  std::cout << "jobs_core_tests: ALL PASS\n";
  return 0;
}
