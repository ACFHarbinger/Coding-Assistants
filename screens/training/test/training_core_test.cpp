// Unit tests for the Qt-free Training core (#229).
#include <iostream>
#include <string>

#include "training_model.hpp"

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

  if (failures == 0) std::cout << "training_core_tests OK\n";
  return failures == 0 ? 0 : 1;
}
