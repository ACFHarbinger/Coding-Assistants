#pragma once

#include "core/json/json_util.hpp"
#include "screens/extract/options/options_model.hpp"

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::extract {

enum class HoldKind {
    Extract,
    ExportGif,
    ExportMp4,
};

enum class QueueExecutionMode {
    Sequential,
    Parallel,
};

struct HoldItem {
    std::string id;
    std::string label;
    HoldKind kind{HoldKind::Extract};
    ExtractOptionsState options;
    int64_t video_duration_ms{0};
    std::string created_at;

    json_util::JsonValue to_json() const;
    static HoldItem from_json(const json_util::JsonValue& v);
};

struct ServerJobEntry {
    std::string id;
    std::string kind;        // "extract"
    std::string action;      // "" (extract) or "export"
    std::string state;       // "queued", "running", "succeeded", "failed", "cancelled", "interrupted"
    std::string created;
    std::string started;
    std::string finished;
    double progress{-1.0};   // 0..1 or <0 when unknown
    std::string status_text;
    std::string error;
    std::string result_output_path;
    int frames_extracted{0};
    double rate_fps{0.0};    // computed from frames_extracted / elapsed_s
    ExtractOptionsState payload_options;

    bool is_terminal() const;
    bool is_active() const { return !is_terminal(); }

    static ServerJobEntry from_server_json(const json_util::JsonValue& v, double now_epoch_s = 0.0);
};

class ExtractQueueModel {
  public:
    // On Hold queue
    const std::vector<HoldItem>& hold_items() const { return hold_; }
    HoldItem& add_hold(const ExtractOptionsState& options,
                       HoldKind kind = HoldKind::Extract,
                       int64_t video_duration_ms = 0,
                       const std::string& created_at = "");
    bool move_hold(size_t from_index, int delta);
    bool remove_hold(const std::string& id);
    void clear_hold();

    // Parity row 68: retargets all held items' output folder when the user changes out_dir.
    size_t retarget_hold_out_dir(const std::string& new_out_dir);

    std::optional<HoldItem> take_hold(const std::string& id);
    std::vector<HoldItem> take_all_hold();

    // Execution mode (parity row 85): Sequential (1 at a time) or Parallel (up to N workers).
    QueueExecutionMode execution_mode() const { return execution_mode_; }
    void set_execution_mode(QueueExecutionMode mode) { execution_mode_ = mode; }
    int parallel_workers() const { return parallel_workers_; }
    void set_parallel_workers(int workers);
    size_t dispatch_limit() const;
    std::vector<HoldItem> take_next_dispatchable(size_t current_active_count);

    // Server jobs (In Process / Finished)
    void sync_server_jobs(const json_util::JsonValue& jobs_response, double now_epoch_s = 0.0);
    std::vector<ServerJobEntry> active_jobs() const;
    std::vector<ServerJobEntry> finished_jobs() const;
    std::optional<ServerJobEntry> find_job(const std::string& id) const;
    bool dismiss_finished_job(const std::string& id);
    size_t clear_finished_jobs();

    // Extracts an ExtractOptionsState + optional seek position from a server job's payload.
    std::optional<ExtractOptionsState> load_config_from_job(const std::string& id) const;

    // Persistence for On Hold queue + dismissed server job IDs
    json_util::JsonValue save_state_json() const;
    void load_state_json(const json_util::JsonValue& v);

  private:
    std::vector<HoldItem> hold_;
    std::vector<ServerJobEntry> server_jobs_;
    std::vector<std::string> dismissed_ids_;
    QueueExecutionMode execution_mode_{QueueExecutionMode::Sequential};
    int parallel_workers_{2};
    uint64_t next_hold_seq_{1};

    bool is_dismissed(const std::string& id) const;
};

std::string to_string(HoldKind kind);
HoldKind parse_hold_kind(const std::string& raw);
std::string to_string(QueueExecutionMode mode);
QueueExecutionMode parse_queue_execution_mode(const std::string& raw);
bool is_terminal_job_state(const std::string& state);
double parse_iso8601_epoch_seconds(const std::string& iso);

}  // namespace rp::dashboard::extract
