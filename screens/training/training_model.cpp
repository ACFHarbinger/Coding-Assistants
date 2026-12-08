// Qt-free core for the native dashboard Training screen (#229).
#include "training_model.hpp"

#include <sstream>

#include "dashboard/core/json/json_util.hpp"

namespace rp::dashboard::training {

using rp::dashboard::json_util::JsonArray;
using rp::dashboard::json_util::JsonObject;
using rp::dashboard::json_util::JsonValue;
using rp::dashboard::json_util::json_parse;
using rp::dashboard::json_util::json_stringify;
using rp::dashboard::json_util::url_encode;

bool parse_training_plan_json(const std::string& body, TrainingPlan& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  TrainingPlan plan;
  plan.output_name = root.find("output_name") ? root.find("output_name")->as_string() : "";
  plan.resolution = static_cast<int>(root.find("resolution") ? root.find("resolution")->as_int() : 0);
  plan.epochs = static_cast<int>(root.find("epochs") ? root.find("epochs")->as_int() : 0);
  plan.repeats = static_cast<int>(root.find("repeats") ? root.find("repeats")->as_int() : 0);
  plan.checkpoint_key = root.find("checkpoint_key") ? root.find("checkpoint_key")->as_string() : "";
  plan.checkpoint_present = root.find("checkpoint_present") && root.find("checkpoint_present")->as_bool();
  plan.sd_scripts_commit =
      root.find("sd_scripts_commit") ? root.find("sd_scripts_commit")->as_string() : "";
  plan.trainer_present = root.find("trainer_present") && root.find("trainer_present")->as_bool();
  plan.dataset_dir = root.find("dataset_dir") ? root.find("dataset_dir")->as_string() : "";
  plan.dataset_present = root.find("dataset_present") && root.find("dataset_present")->as_bool();
  plan.command = root.find("command") ? root.find("command")->as_string() : "";
  if (const JsonValue* notes = root.find("notes"); notes != nullptr && notes->is_array()) {
    for (const JsonValue& note : *notes->as_array()) {
      if (note.is_string()) plan.notes.push_back(note.as_string());
    }
  }
  out = std::move(plan);
  return true;
}

bool parse_networks_json(const std::string& body, std::vector<NetworkVariant>& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  const JsonValue* variants = root.find("variants");
  if (variants == nullptr || !variants->is_array()) return false;
  std::vector<NetworkVariant> parsed;
  for (const JsonValue& entry : *variants->as_array()) {
    if (!entry.is_object()) continue;
    NetworkVariant variant;
    variant.id = entry.find("id") ? entry.find("id")->as_string() : "";
    variant.module = entry.find("module") ? entry.find("module")->as_string() : "";
    variant.available = entry.find("available") && entry.find("available")->as_bool();
    variant.dim = static_cast<int>(entry.find("dim") ? entry.find("dim")->as_int() : 0);
    variant.alpha = static_cast<int>(entry.find("alpha") ? entry.find("alpha")->as_int() : 0);
    variant.command = entry.find("command") ? entry.find("command")->as_string() : "";
    variant.reason = entry.find("reason") ? entry.find("reason")->as_string() : "";
    variant.note = entry.find("note") ? entry.find("note")->as_string() : "";
    parsed.push_back(std::move(variant));
  }
  out = std::move(parsed);
  return true;
}

bool parse_browse_json(const std::string& body, BrowseResult& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  BrowseResult result;
  result.path = root.find("path") ? root.find("path")->as_string() : "";
  if (const JsonValue* dirs = root.find("directories"); dirs != nullptr && dirs->is_array()) {
    for (const JsonValue& dir : *dirs->as_array()) {
      if (dir.is_string()) result.directories.push_back(dir.as_string());
    }
  }
  if (const JsonValue* images = root.find("images"); images != nullptr && images->is_array()) {
    for (const JsonValue& image : *images->as_array()) {
      if (image.is_string()) result.images.push_back(image.as_string());
    }
  }
  out = std::move(result);
  return true;
}

std::string browse_url(const std::string& path) {
  return std::string("/browse?path=") + url_encode(path);
}

std::string join_browse_path(const std::string& base, const std::string& name) {
  std::string clean = base;
  while (!clean.empty() && clean.back() == '/') clean.pop_back();
  return clean + "/" + name;
}

namespace {

WorkbenchRunSummary parse_run_summary_object(const JsonValue& entry) {
  WorkbenchRunSummary run;
  run.id = entry.find("id") ? entry.find("id")->as_string() : "";
  run.kind = entry.find("kind") ? entry.find("kind")->as_string() : "";
  run.name = entry.find("name") ? entry.find("name")->as_string() : "";
  run.status = entry.find("status") ? entry.find("status")->as_string() : "";
  run.gpu = entry.find("gpu") && entry.find("gpu")->as_bool();
  if (const JsonValue* slot = entry.find("gpu_slot"); slot != nullptr && slot->is_number()) {
    run.gpu_slot = static_cast<int>(slot->as_int(-1));
  }
  if (const JsonValue* step = entry.find("latest_step"); step != nullptr && step->is_number()) {
    run.latest_step = static_cast<int>(step->as_int(-1));
  }
  run.checkpoint_count =
      static_cast<int>(entry.find("checkpoint_count") ? entry.find("checkpoint_count")->as_int(0) : 0);
  run.created_at = entry.find("created_at") ? entry.find("created_at")->as_string() : "";
  run.error = entry.find("error") ? entry.find("error")->as_string() : "";
  return run;
}

}  // namespace

bool parse_workbench_runs_json(const std::string& body, std::vector<WorkbenchRunSummary>& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  const JsonValue* runs = root.find("runs");
  if (runs == nullptr || !runs->is_array()) return false;
  std::vector<WorkbenchRunSummary> parsed;
  for (const JsonValue& entry : *runs->as_array()) {
    if (!entry.is_object()) continue;
    parsed.push_back(parse_run_summary_object(entry));
  }
  out = std::move(parsed);
  return true;
}

bool parse_workbench_run_detail_json(const std::string& body, WorkbenchRunDetail& out) {
  JsonValue root;
  if (!json_parse(body, root) || !root.is_object()) return false;
  if (root.find("id") == nullptr || !root.find("id")->is_string()) return false;
  WorkbenchRunDetail detail;
  detail.summary = parse_run_summary_object(root);
  detail.next_log_seq =
      static_cast<int>(root.find("next_log_seq") ? root.find("next_log_seq")->as_int(0) : 0);
  detail.next_metric_seq =
      static_cast<int>(root.find("next_metric_seq") ? root.find("next_metric_seq")->as_int(0) : 0);
  detail.next_checkpoint_seq = static_cast<int>(
      root.find("next_checkpoint_seq") ? root.find("next_checkpoint_seq")->as_int(0) : 0);
  if (const JsonValue* logs = root.find("logs"); logs != nullptr && logs->is_array()) {
    for (const JsonValue& row : *logs->as_array()) {
      if (!row.is_object()) continue;
      WorkbenchLogLine line;
      line.seq = static_cast<int>(row.find("seq") ? row.find("seq")->as_int(0) : 0);
      line.stream = row.find("stream") ? row.find("stream")->as_string("stdout") : "stdout";
      line.line = row.find("line") ? row.find("line")->as_string() : "";
      detail.logs.push_back(std::move(line));
    }
  }
  if (const JsonValue* metrics = root.find("metrics"); metrics != nullptr && metrics->is_array()) {
    for (const JsonValue& row : *metrics->as_array()) {
      if (!row.is_object()) continue;
      WorkbenchMetricPoint pt;
      pt.seq = static_cast<int>(row.find("seq") ? row.find("seq")->as_int(0) : 0);
      if (const JsonValue* st = row.find("step"); st != nullptr && st->is_number()) {
        pt.step = static_cast<int>(st->as_int(-1));
      }
      if (const JsonValue* vals = row.find("values"); vals != nullptr && vals->is_object()) {
        std::ostringstream oss;
        bool first = true;
        for (const auto& [k, v] : *vals->as_object()) {
          if (!first) oss << "  ";
          first = false;
          oss << k << "=";
          if (v.is_int()) {
            oss << v.as_int();
          } else if (v.is_number()) {
            oss << v.as_double();
          } else {
            oss << v.as_string();
          }
        }
        pt.summary = oss.str();
      }
      detail.metrics.push_back(std::move(pt));
    }
  }
  if (const JsonValue* ckpts = root.find("checkpoints"); ckpts != nullptr && ckpts->is_array()) {
    for (const JsonValue& row : *ckpts->as_array()) {
      if (!row.is_object()) continue;
      WorkbenchCheckpoint ck;
      ck.seq = static_cast<int>(row.find("seq") ? row.find("seq")->as_int(0) : 0);
      if (const JsonValue* st = row.find("step"); st != nullptr && st->is_number()) {
        ck.step = static_cast<int>(st->as_int(-1));
      }
      ck.path = row.find("path") ? row.find("path")->as_string() : "";
      detail.checkpoints.push_back(std::move(ck));
    }
  }
  out = std::move(detail);
  return true;
}

std::string build_workbench_launch_payload(const std::string& kind,
                                           const std::string& name,
                                           bool gpu,
                                           int gpu_slot,
                                           bool dry_run,
                                           const std::vector<std::string>& overrides) {
  JsonObject obj;
  obj["kind"] = JsonValue(kind);
  obj["name"] = JsonValue(name);
  obj["gpu"] = JsonValue(gpu);
  if (gpu) {
    obj["gpu_slot"] = JsonValue(gpu_slot);
  }
  obj["dry_run"] = JsonValue(dry_run);
  JsonArray arr;
  for (const std::string& ov : overrides) {
    if (!ov.empty()) arr.emplace_back(ov);
  }
  obj["overrides"] = JsonValue(std::move(arr));
  return json_stringify(JsonValue(std::move(obj)));
}

bool is_terminal_run_status(const std::string& status) {
  return status == "done" || status == "failed" || status == "cancelled";
}

}  // namespace rp::dashboard::training
