#include "jobs_model.hpp"

#include <algorithm>
#include <cctype>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::jobs {

namespace {

using json_lite::Value;

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  for (char& c : out) {
    c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  }
  return out;
}

std::string trim(std::string_view sv) {
  while (!sv.empty() && std::isspace(static_cast<unsigned char>(sv.front()))) sv.remove_prefix(1);
  while (!sv.empty() && std::isspace(static_cast<unsigned char>(sv.back()))) sv.remove_suffix(1);
  return std::string(sv);
}

bool parse_job_value(const Value& j, JobRecord& out) {
  if (!j.is_object()) return false;
  out = JobRecord{};
  out.id = j.string_or("id");
  if (out.id.empty()) return false;
  out.workflow = j.string_or("workflow");
  out.prompt = j.string_or("prompt");
  out.seed = j.int_or("seed", 0);
  out.asset_id = j.string_or("asset_id");
  out.status = j.string_or("status", "pending");
  out.created = j.string_or("created");
  out.note = j.string_or("note");
  if (const auto* edits = j.find("edits"); edits && edits->is_array()) {
    out.edit_count = static_cast<int>(edits->arr_val.size());
  }
  out.image_sha256 = j.string_or("image_sha256");
  out.width = static_cast<int>(j.int_or("width", 0));
  out.height = static_cast<int>(j.int_or("height", 0));
  out.has_image = j.bool_or("has_image", false);
  out.decision_at = j.opt_string("decision_at");
  if (auto r = j.opt_int("overseer_rating")) {
    out.overseer_rating = static_cast<int>(*r);
  }
  if (const auto* comfy = j.find("comfy"); comfy && comfy->is_object()) {
    ComfyProbeInfo ci;
    ci.reachable = comfy->bool_or("reachable", false);
    ci.batch_command = comfy->string_or("batch_command");
    out.comfy = std::move(ci);
  }
  return true;
}

}  // namespace

bool parse_workflows_json(std::string_view json,
                          std::vector<std::string>& out,
                          std::string* error_out) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) {
    if (error_out) *error_out = "Invalid JSON for /workflows";
    return false;
  }
  out.clear();
  if (const auto* arr = root.find("workflows"); arr && arr->is_array()) {
    for (const auto& item : arr->arr_val) {
      if (item.is_string()) out.push_back(item.str_val);
    }
  }
  return true;
}

bool parse_jobs_list_json(std::string_view json,
                          std::vector<JobRecord>& out,
                          std::string* error_out) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) {
    if (error_out) *error_out = "Invalid JSON for /jobs";
    return false;
  }
  out.clear();
  if (const auto* arr = root.find("jobs"); arr && arr->is_array()) {
    for (const auto& item : arr->arr_val) {
      JobRecord rec;
      if (parse_job_value(item, rec)) {
        out.push_back(std::move(rec));
      }
    }
  }
  return true;
}

bool parse_job_json(std::string_view json, JobRecord& out, std::string* error_out) {
  Value root;
  if (!json_lite::parse(json, root) || !parse_job_value(root, out)) {
    if (error_out) *error_out = "Invalid JSON for job";
    return false;
  }
  return true;
}

StatusTone classify_job_status(std::string_view status) {
  const std::string s = to_lower(status);
  if (s == "kept" || s == "done") return StatusTone::Ok;
  if (s == "rejected" || s == "failed" || s == "cancelled") return StatusTone::Error;
  return StatusTone::Warn;
}

std::vector<JobRecord> filter_jobs(const std::vector<JobRecord>& jobs,
                                   JobFilter status_filter,
                                   std::string_view query) {
  const std::string q = to_lower(trim(query));
  std::vector<JobRecord> out;
  for (const auto& item : jobs) {
    const std::string st = to_lower(item.status);
    if (status_filter == JobFilter::Pending && st != "pending") continue;
    if (status_filter == JobFilter::Kept && st != "kept") continue;
    if (status_filter == JobFilter::Rejected && st != "rejected") continue;
    if (!q.empty()) {
      const bool hit = to_lower(item.id).find(q) != std::string::npos ||
                       to_lower(item.asset_id).find(q) != std::string::npos ||
                       to_lower(item.workflow).find(q) != std::string::npos ||
                       to_lower(item.prompt).find(q) != std::string::npos ||
                       to_lower(item.image_sha256).find(q) != std::string::npos;
      if (!hit) continue;
    }
    out.push_back(item);
  }
  return out;
}

std::string format_showing_count(std::size_t shown, std::size_t total) {
  return "Showing " + std::to_string(shown) + " of " + std::to_string(total);
}

std::string build_create_job_payload(const std::string& workflow,
                                     const std::string& prompt,
                                     int64_t seed,
                                     const std::string& asset_id) {
  Value obj = Value::object({
      {"workflow", Value::string(workflow)},
      {"prompt", Value::string(prompt)},
      {"seed", Value::integer(std::max<int64_t>(0, seed))},
  });
  const std::string clean_asset = trim(asset_id);
  if (!clean_asset.empty()) {
    obj.obj_val.emplace_back("asset_id", Value::string(clean_asset));
  }
  return json_lite::dump(obj);
}

std::string build_edit_job_payload(const CropEditParams& params) {
  Value obj = Value::object();
  if (params.w.has_value() && params.h.has_value() && *params.w > 0 && *params.h > 0) {
    obj.obj_val.emplace_back("x", Value::integer(params.x.value_or(0)));
    obj.obj_val.emplace_back("y", Value::integer(params.y.value_or(0)));
    obj.obj_val.emplace_back("w", Value::integer(*params.w));
    obj.obj_val.emplace_back("h", Value::integer(*params.h));
  }
  if (params.rotate.has_value()) {
    obj.obj_val.emplace_back("rotate", Value::integer(*params.rotate));
  }
  return json_lite::dump(obj);
}

std::string build_rating_payload(int overseer_rating, const std::string& note) {
  const int clamped = std::clamp(overseer_rating, 1, 5);
  return json_lite::dump(Value::object({
      {"overseer_rating", Value::integer(clamped)},
      {"note", Value::string(note)},
  }));
}

std::string build_decision_payload(const std::string& decision, const std::string& note) {
  return json_lite::dump(Value::object({
      {"decision", Value::string(decision)},
      {"note", Value::string(note)},
  }));
}

namespace {

bool parse_wb_record_value(const Value& v, WorkbenchJobRecord& out) {
  if (!v.is_object()) return false;
  out = WorkbenchJobRecord{};
  out.id = v.string_or("id");
  if (out.id.empty()) return false;
  out.kind = v.string_or("kind");
  out.name = v.string_or("name");
  out.status = v.string_or("status");
  if (const Value* g = v.find("gpu"); g != nullptr && g->type == Value::Type::Bool) {
    out.gpu = g->bool_val;
  }
  out.gpu_slot = static_cast<int>(v.int_or("gpu_slot", -1));
  out.latest_step = static_cast<int>(v.int_or("latest_step", -1));
  out.checkpoint_count = static_cast<int>(v.int_or("checkpoint_count", 0));
  out.created_at = v.string_or("created_at");
  out.error = v.string_or("error");
  return true;
}

}  // namespace

bool parse_workbench_jobs_json(std::string_view json,
                               std::vector<WorkbenchJobRecord>& out,
                               std::string* error_out) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) {
    if (error_out) *error_out = "Invalid JSON for /workbench/runs";
    return false;
  }
  const Value* runs = root.find("runs");
  if (runs == nullptr || !runs->is_array()) {
    if (error_out) *error_out = "Missing 'runs' array";
    return false;
  }
  out.clear();
  for (const Value& item : runs->arr_val) {
    WorkbenchJobRecord rec;
    if (parse_wb_record_value(item, rec)) {
      out.push_back(std::move(rec));
    }
  }
  return true;
}

bool parse_workbench_job_detail_json(std::string_view json,
                                     WorkbenchJobRecord& out,
                                     WorkbenchJobStream& stream_out,
                                     std::string* error_out) {
  Value root;
  if (!json_lite::parse(json, root) || !parse_wb_record_value(root, out)) {
    if (error_out) *error_out = "Invalid JSON for workbench run detail";
    return false;
  }
  stream_out = WorkbenchJobStream{};
  stream_out.next_log_seq = static_cast<int>(root.int_or("next_log_seq", 0));
  stream_out.next_metric_seq = static_cast<int>(root.int_or("next_metric_seq", 0));
  stream_out.next_checkpoint_seq = static_cast<int>(root.int_or("next_checkpoint_seq", 0));
  if (const Value* logs = root.find("logs"); logs != nullptr && logs->is_array()) {
    for (const Value& row : logs->arr_val) {
      if (row.is_object()) stream_out.log_lines.push_back(row.string_or("line"));
    }
  }
  if (const Value* metrics = root.find("metrics"); metrics != nullptr && metrics->is_array()) {
    for (const Value& row : metrics->arr_val) {
      if (!row.is_object()) continue;
      std::string line;
      const int64_t step = row.int_or("step", -1);
      if (step >= 0) {
        line += "step " + std::to_string(step) + ": ";
      }
      if (const Value* vals = row.find("values"); vals != nullptr && vals->is_object()) {
        bool first = true;
        for (const auto& [k, v] : vals->obj_val) {
          if (!first) line += "  ";
          first = false;
          line += k + "=" + json_lite::dump(v);
        }
      }
      stream_out.metric_lines.push_back(std::move(line));
    }
  }
  if (const Value* ckpts = root.find("checkpoints"); ckpts != nullptr && ckpts->is_array()) {
    for (const Value& row : ckpts->arr_val) {
      if (row.is_object()) stream_out.checkpoint_paths.push_back(row.string_or("path"));
    }
  }
  return true;
}

std::string build_workbench_job_payload(const std::string& kind,
                                        const std::string& name,
                                        bool gpu,
                                        int gpu_slot,
                                        bool dry_run,
                                        const std::vector<std::string>& overrides) {
  Value obj = Value::object({
      {"kind", Value::string(kind)},
      {"name", Value::string(name)},
      {"gpu", Value::boolean(gpu)},
      {"dry_run", Value::boolean(dry_run)},
  });
  if (gpu) {
    obj.obj_val.emplace_back("gpu_slot", Value::integer(gpu_slot));
  }
  Value arr = Value::array();
  for (const std::string& ov : overrides) {
    if (!ov.empty()) arr.arr_val.push_back(Value::string(ov));
  }
  obj.obj_val.emplace_back("overrides", std::move(arr));
  return json_lite::dump(obj);
}

}  // namespace rp::dashboard::jobs
