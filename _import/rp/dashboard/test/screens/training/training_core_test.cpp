// Unit tests for the Qt-free Training core (#229).
#include <iostream>
#include <string>

#include "screens/training/training_model.hpp"

using namespace rp::dashboard::training;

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
  TrainingPlan plan;
  check(parse_training_plan_json(
            R"({"output_name": "rogue_play_style_v1", "resolution": 1024, "epochs": 10,
                 "repeats": 10, "checkpoint_key": "checkpoints/xl.safetensors",
                 "checkpoint_present": true, "sd_scripts_commit": "abc123def4567890",
                 "trainer_present": true, "dataset_dir": "/data/ds", "dataset_present": false,
                 "command": "bash pipeline/src/train/lora/train_lora.sh",
                 "notes": ["a", "b"]})",
            plan),
        "parse plan");
  check(plan.output_name == "rogue_play_style_v1" && plan.resolution == 1024, "plan scalars");
  check(plan.checkpoint_present && plan.trainer_present && !plan.dataset_present, "plan flags");
  check(plan.sd_scripts_commit == "abc123def4567890", "commit string");
  check(plan.notes.size() == 2 && plan.command.find("train_lora.sh") != std::string::npos,
        "notes + command");

  std::vector<NetworkVariant> variants;
  check(parse_networks_json(
            R"({"variants": [
                 {"id": "lora", "module": "networks.lora", "available": true, "dim": 32,
                  "alpha": 16, "command": "bash x.sh", "reason": "", "note": "n"},
                 {"id": "dora", "module": "networks.dora", "available": false, "dim": 32,
                  "alpha": 16, "command": "python3 y", "reason": "no networks/dora.py", "note": ""}
               ], "disclaimer": "d"})",
            variants),
        "parse variants");
  check(variants.size() == 2 && variants[0].available && !variants[1].available, "variant flags");
  check(variants[1].reason.find("dora.py") != std::string::npos, "variant reason");

  BrowseResult browse;
  check(parse_browse_json(R"({"path": "/home/u", "directories": ["a", "b"], "images": ["c.png"]})",
                          browse),
        "parse browse");
  check(browse.directories.size() == 2 && browse.images.size() == 1, "browse lists");

  check(join_browse_path("/a/b/", "c") == "/a/b/c", "join strips trailing slash");
  check(join_browse_path("/a/b", "c") == "/a/b/c", "join plain");
  check(join_browse_path("", "c") == "/c", "join empty base");
  check(browse_url("/a b/c") == "/browse?path=%2Fa%20b%2Fc", "browse url encodes");

  check(!parse_training_plan_json("nope", plan), "reject malformed");
  check(!parse_networks_json("{\"variants\": {}}", variants), "reject non-array variants");

  // Workbench L2 run list, detail stream, and launch payload.
  std::vector<WorkbenchRunSummary> wb_runs;
  check(parse_workbench_runs_json(
            R"({"runs": [{"id": "0123456789abcdef", "kind": "train", "name": "lora_v1",
                          "status": "running", "gpu": true, "gpu_slot": 1,
                          "latest_step": 12, "checkpoint_count": 2,
                          "created_at": "2026-12-02T03:00:00Z", "error": ""}]})",
            wb_runs),
        "parse workbench runs");
  check(wb_runs.size() == 1 && wb_runs[0].kind == "train" && wb_runs[0].gpu && wb_runs[0].gpu_slot == 1,
        "workbench run summary fields");

  WorkbenchRunDetail detail;
  check(parse_workbench_run_detail_json(
            R"({"id": "0123456789abcdef", "kind": "finetune", "name": "ft_1",
                "status": "done", "gpu": true, "gpu_slot": 0, "checkpoint_count": 1,
                "next_log_seq": 2, "next_metric_seq": 1, "next_checkpoint_seq": 1,
                "logs": [{"seq": 1, "stream": "stdout", "line": "hello"}],
                "metrics": [{"seq": 1, "step": 5, "values": {"loss": 0.42}}],
                "checkpoints": [{"seq": 1, "step": 5, "path": "/tmp/step5.safetensors"}]})",
            detail),
        "parse workbench run detail");
  check(detail.logs.size() == 1 && detail.logs[0].line == "hello", "detail logs");
  check(detail.metrics.size() == 1 && detail.metrics[0].step == 5 &&
            detail.metrics[0].summary.find("loss=") != std::string::npos,
        "detail metrics");
  check(detail.checkpoints.size() == 1 && detail.checkpoints[0].path == "/tmp/step5.safetensors",
        "detail checkpoints");
  check(is_terminal_run_status("done") && is_terminal_run_status("failed") &&
            !is_terminal_run_status("running"),
        "terminal status check");

  const std::string launch_json =
      build_workbench_launch_payload("train", "lora_smoke", true, 1, true, {"task=train"});
  check(launch_json.find("\"kind\":\"train\"") != std::string::npos &&
            launch_json.find("\"gpu_slot\":1") != std::string::npos &&
            launch_json.find("\"dry_run\":true") != std::string::npos,
        "launch payload");

  if (failures == 0) std::cout << "training_core_tests OK\n";
  return failures == 0 ? 0 : 1;
}
