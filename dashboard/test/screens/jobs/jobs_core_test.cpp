#include <cstdlib>
#include <iostream>

#include "screens/jobs/jobs_model.hpp"
#include "core/json/json_lite.hpp"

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
  expect(filter_jobs(jobs, JobFilter::Pending, "ChArLoTtE").size() == 1, "filter query folds case");
  {
    const std::string pending_id = jobs[0].id;
    const std::string kept_id = jobs[1].id;
    const auto by_hash = filter_jobs(jobs, JobFilter::All, "0123456789abcdef");
    expect(by_hash.size() == 1 && by_hash[0].id == kept_id, "filter hash keeps the job id");
    expect(filter_jobs(jobs, JobFilter::Kept, "  CHARLOTTE  ").empty(),
           "status filter still applies when the query names another job");
    expect(jobs.size() == 2 && jobs[0].id == pending_id && jobs[1].id == kept_id,
           "filter_jobs does not drop source job identity");
  }
  expect(format_showing_count(1, 2) == "Showing 1 of 2", "showing count");
  expect(format_showing_count(0, 0) == "Showing 0 of 0", "showing count empty");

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
             v.string_or("decision") == "keep" && v.string_or("note") == "ok",
         "keep payload");
  expect(rp::dashboard::json_lite::parse(build_decision_payload("reject", "no"), v) &&
             v.string_or("decision") == "reject" && v.string_or("note") == "no",
         "reject payload");

  CropEditParams ep;
  ep.x = 10;
  ep.y = 20;
  ep.w = 100;
  ep.h = 200;
  ep.rotate = 90;
  expect(rp::dashboard::json_lite::parse(build_edit_job_payload(ep), v) &&
             v.int_or("w") == 100 && v.int_or("rotate") == 90,
         "edit payload");

  // Workbench L2 job list, detail stream, status tones, and launch payload.
  expect(classify_job_status("done") == StatusTone::Ok, "done -> Ok");
  expect(classify_job_status("failed") == StatusTone::Error, "failed -> Error");
  expect(classify_job_status("cancelled") == StatusTone::Error, "cancelled -> Error");
  expect(classify_job_status("waiting_gpu") == StatusTone::Warn, "waiting_gpu -> Warn");

  std::vector<WorkbenchJobRecord> wb_jobs;
  expect(parse_workbench_jobs_json(
             R"({"runs":[{"id":"0123456789abcdef","kind":"solver","name":"alns_1",
                          "status":"running","gpu":false,"gpu_slot":null,"checkpoint_count":0}]})",
             wb_jobs) &&
             wb_jobs.size() == 1 && wb_jobs[0].kind == "solver" && !wb_jobs[0].is_terminal(),
         "parse workbench jobs list");

  WorkbenchJobRecord wb_detail;
  WorkbenchJobStream wb_stream;
  expect(parse_workbench_job_detail_json(
             R"({"id":"0123456789abcdef","kind":"comfyui","name":"dry_1","status":"done",
                 "gpu":true,"gpu_slot":0,"checkpoint_count":1,
                 "next_log_seq":1,"next_metric_seq":1,"next_checkpoint_seq":1,
                 "logs":[{"seq":1,"stream":"stdout","line":"ok"}],
                 "metrics":[{"seq":1,"step":3,"values":{"score":0.85}}],
                 "checkpoints":[{"seq":1,"path":"/tmp/ckpt.safetensors"}]})",
             wb_detail, wb_stream) &&
             wb_detail.is_terminal() && wb_stream.log_lines.size() == 1 &&
             wb_stream.metric_lines.size() == 1 && wb_stream.checkpoint_paths.size() == 1,
         "parse workbench job detail stream");

  expect(rp::dashboard::json_lite::parse(
             build_workbench_job_payload("solver", "vrp_1", false, 0, true, {"list"}), v) &&
             v.string_or("kind") == "solver" && v.string_or("name") == "vrp_1",
         "workbench job launch payload");

  std::cout << "jobs_core_tests: ALL PASS\n";
  return 0;
}
