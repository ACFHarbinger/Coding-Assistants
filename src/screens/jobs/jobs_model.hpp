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

struct WorkbenchJobRecord {
  std::string id;
  std::string kind;
  std::string name;
  std::string status;
  bool gpu = false;
  int gpu_slot = -1;
  int latest_step = -1;
  int checkpoint_count = 0;
  std::string created_at;
  std::string error;

  std::string short_id() const { return id.size() > 8 ? id.substr(0, 8) : id; }
  bool is_terminal() const {
    return status == "done" || status == "failed" || status == "cancelled";
  }
};

struct WorkbenchJobStream {
  std::vector<std::string> log_lines;
  std::vector<std::string> metric_lines;
  std::vector<std::string> checkpoint_paths;
  int next_log_seq = 0;
  int next_metric_seq = 0;
  int next_checkpoint_seq = 0;
};

bool parse_workflows_json(std::string_view json,
                          std::vector<std::string>& out,
                          std::string* error_out = nullptr);
bool parse_jobs_list_json(std::string_view json,
                          std::vector<JobRecord>& out,
                          std::string* error_out = nullptr);
bool parse_job_json(std::string_view json, JobRecord& out, std::string* error_out = nullptr);
bool parse_workbench_jobs_json(std::string_view json,
                               std::vector<WorkbenchJobRecord>& out,
                               std::string* error_out = nullptr);
bool parse_workbench_job_detail_json(std::string_view json,
                                     WorkbenchJobRecord& out,
                                     WorkbenchJobStream& stream_out,
                                     std::string* error_out = nullptr);

StatusTone classify_job_status(std::string_view status);
std::vector<JobRecord> filter_jobs(const std::vector<JobRecord>& jobs,
                                   JobFilter status_filter,
                                   std::string_view query);
// Visible-row readout for the queue list. Filtering copies records; it does
// not change the source job id used by Keep and Reject.
std::string format_showing_count(std::size_t shown, std::size_t total);

// Request JSON builders matching control/src/artlab/jobs.py, control/src/server/ & control/src/dashboard/api/.
std::string build_create_job_payload(const std::string& workflow,
                                     const std::string& prompt,
                                     int64_t seed,
                                     const std::string& asset_id);
std::string build_edit_job_payload(const CropEditParams& params);
std::string build_rating_payload(int overseer_rating, const std::string& note);
std::string build_decision_payload(const std::string& decision, const std::string& note);
std::string build_workbench_job_payload(const std::string& kind,
                                        const std::string& name,
                                        bool gpu,
                                        int gpu_slot,
                                        bool dry_run,
                                        const std::vector<std::string>& overrides);

}  // namespace rp::dashboard::jobs
