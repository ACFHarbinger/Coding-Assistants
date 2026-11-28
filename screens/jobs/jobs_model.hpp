#pragma once

// Qt-free C++17 model for the native Dashboard Job Queue screen (#222).
// Ports dashboard/src/screens/JobQueue.tsx against control/src/artlab/jobs.py.

#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::jobs {

enum class JobFilter {
  All,
  Pending,
  Kept,
  Rejected
};

enum class StatusTone {
  Ok,
  Warn,
  Error
};

struct ComfyProbeInfo {
  bool reachable = false;
  std::string batch_command;
};

struct JobRecord {
  std::string id;
  std::string workflow;
  std::string prompt;
  int64_t seed = 0;
  std::string asset_id;
  std::string status;
  std::string created;
  std::string note;
  int edit_count = 0;
  std::string image_sha256;
  int width = 0;
  int height = 0;
  bool has_image = false;
  std::optional<ComfyProbeInfo> comfy;
  std::optional<std::string> decision_at;
  std::optional<int> overseer_rating;

  std::string short_id() const { return id.size() > 8 ? id.substr(0, 8) : id; }
  std::string display_title() const { return !asset_id.empty() ? asset_id : workflow; }
  bool is_decided() const { return status == "kept" || status == "rejected"; }
};

struct CropEditParams {
  std::optional<int> x;
  std::optional<int> y;
  std::optional<int> w;
  std::optional<int> h;
  std::optional<int> rotate;  // 0, 90, 180, 270
};

bool parse_workflows_json(std::string_view json,
                          std::vector<std::string>& out,
                          std::string* error_out = nullptr);
bool parse_jobs_list_json(std::string_view json,
                          std::vector<JobRecord>& out,
                          std::string* error_out = nullptr);
bool parse_job_json(std::string_view json, JobRecord& out, std::string* error_out = nullptr);

StatusTone classify_job_status(std::string_view status);
std::vector<JobRecord> filter_jobs(const std::vector<JobRecord>& jobs,
                                   JobFilter status_filter,
                                   std::string_view query);

// Request JSON builders matching control/src/artlab/{jobs,server}.py & dashboard/api.py.
std::string build_create_job_payload(const std::string& workflow,
                                     const std::string& prompt,
                                     int64_t seed,
                                     const std::string& asset_id);
std::string build_edit_job_payload(const CropEditParams& params);
std::string build_rating_payload(int overseer_rating, const std::string& note);
std::string build_decision_payload(const std::string& decision, const std::string& note);

}  // namespace rp::dashboard::jobs
