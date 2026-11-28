#include "jobs_model.hpp"

#include <algorithm>
#include <cctype>

#include "json_lite.hpp"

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
  if (s == "kept") return StatusTone::Ok;
  if (s == "rejected") return StatusTone::Error;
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
                       to_lower(item.prompt).find(q) != std::string::npos;
      if (!hit) continue;
    }
    out.push_back(item);
  }
  return out;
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

}  // namespace rp::dashboard::jobs
