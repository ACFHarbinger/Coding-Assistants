#include "queue_model.hpp"

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <ctime>

namespace rp::dashboard::extract {

namespace {

std::string to_lower(std::string s) {
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

std::string make_hold_label(const ExtractOptionsState& opts, HoldKind kind) {
    const std::string stem = stem_from_path(opts.source);
    std::string range_str = "full";
    if (opts.range.has_value() && opts.range->valid()) {
        range_str = format_time_ms(opts.range->start_ms) + "-" + format_time_ms(opts.range->end_ms);
    }
    std::string tag = to_string(opts.mode);
    if (kind == HoldKind::ExportGif) tag = "GIF";
    else if (kind == HoldKind::ExportMp4) tag = "MP4";
    return stem + " (" + range_str + ") [" + tag + " · " + to_string(opts.size) + "]";
}

}  // namespace

std::string to_string(HoldKind kind) {
    switch (kind) {
        case HoldKind::Extract: return "extract";
        case HoldKind::ExportGif: return "gif";
        case HoldKind::ExportMp4: return "mp4";
    }
    return "extract";
}

HoldKind parse_hold_kind(const std::string& raw) {
    const std::string low = to_lower(raw);
    if (low == "gif") return HoldKind::ExportGif;
    if (low == "mp4") return HoldKind::ExportMp4;
    return HoldKind::Extract;
}

std::string to_string(QueueExecutionMode mode) {
    return (mode == QueueExecutionMode::Parallel) ? "parallel" : "sequential";
}

QueueExecutionMode parse_queue_execution_mode(const std::string& raw) {
    return (to_lower(raw) == "parallel") ? QueueExecutionMode::Parallel
                                         : QueueExecutionMode::Sequential;
}

bool is_terminal_job_state(const std::string& state) {
    const std::string s = to_lower(state);
    return s == "succeeded" || s == "failed" || s == "cancelled" || s == "interrupted";
}

double parse_iso8601_epoch_seconds(const std::string& iso) {
    if (iso.size() < 19) return 0.0;
    int Y = 0, M = 0, D = 0, h = 0, m = 0, s = 0;
    if (std::sscanf(iso.c_str(), "%d-%d-%dT%d:%d:%d", &Y, &M, &D, &h, &m, &s) != 6 &&
        std::sscanf(iso.c_str(), "%d-%d-%d %d:%d:%d", &Y, &M, &D, &h, &m, &s) != 6) {
        return 0.0;
    }
    std::tm tm_val{};
    tm_val.tm_year = Y - 1900;
    tm_val.tm_mon = M - 1;
    tm_val.tm_mday = D;
    tm_val.tm_hour = h;
    tm_val.tm_min = m;
    tm_val.tm_sec = s;
    return static_cast<double>(timegm(&tm_val));
}

json_util::JsonValue HoldItem::to_json() const {
    json_util::JsonObject obj;
    obj["id"] = id;
    obj["label"] = label;
    obj["kind"] = to_string(kind);
    obj["options"] = options.to_json();
    obj["video_duration_ms"] = video_duration_ms;
    obj["created_at"] = created_at;
    return json_util::JsonValue(std::move(obj));
}

HoldItem HoldItem::from_json(const json_util::JsonValue& v) {
    HoldItem item;
    if (const auto* f = v.find("id")) item.id = f->as_string();
    if (const auto* f = v.find("label")) item.label = f->as_string();
    if (const auto* f = v.find("kind")) item.kind = parse_hold_kind(f->as_string());
    if (const auto* f = v.find("options")) item.options = ExtractOptionsState::from_json(*f);
    if (const auto* f = v.find("video_duration_ms")) item.video_duration_ms = f->as_int(0);
    if (const auto* f = v.find("created_at")) item.created_at = f->as_string();
    if (item.label.empty()) item.label = make_hold_label(item.options, item.kind);
    return item;
}

bool ServerJobEntry::is_terminal() const {
    return is_terminal_job_state(state);
}

ServerJobEntry ServerJobEntry::from_server_json(const json_util::JsonValue& v, double now_epoch_s) {
    ServerJobEntry entry;
    if (const auto* f = v.find("id")) entry.id = f->as_string();
    if (const auto* f = v.find("kind")) entry.kind = f->as_string();
    if (const auto* f = v.find("state")) entry.state = f->as_string();
    if (const auto* f = v.find("created")) entry.created = f->as_string();
    if (const auto* f = v.find("started")) entry.started = f->as_string();
    if (const auto* f = v.find("finished")) entry.finished = f->as_string();
    if (const auto* f = v.find("progress"); f && f->is_number()) entry.progress = f->as_double(-1.0);
    if (const auto* f = v.find("status_text")) entry.status_text = f->as_string();
    if (const auto* f = v.find("error")) entry.error = f->as_string();

    if (const auto* payload = v.find("payload"); payload && payload->is_object()) {
        entry.payload_options = ExtractOptionsState::from_json(*payload);
        if (const auto* act = payload->find("action")) entry.action = act->as_string();
        if (const auto* out = payload->find("out"); out && out->is_string() && entry.payload_options.out_dir.empty()) {
            entry.payload_options.out_dir = out->as_string();
        }
    }

    if (const auto* res = v.find("result"); res && res->is_object()) {
        if (const auto* op = res->find("output_path")) entry.result_output_path = op->as_string();
        if (const auto* fr = res->find("frames"); fr && fr->is_array()) {
            entry.frames_extracted = static_cast<int>(fr->as_array()->size());
        } else if (const auto* kept = res->find("kept_frames"); kept && kept->is_number()) {
            entry.frames_extracted = static_cast<int>(kept->as_int(0));
        } else if (const auto* cnt = res->find("count"); cnt && cnt->is_number()) {
            entry.frames_extracted = static_cast<int>(cnt->as_int(0));
        }
    }

    const double start_s = parse_iso8601_epoch_seconds(entry.started);
    const double end_s = entry.finished.empty() ? now_epoch_s : parse_iso8601_epoch_seconds(entry.finished);
    if (entry.frames_extracted > 0 && start_s > 0.0 && end_s > start_s) {
        entry.rate_fps = static_cast<double>(entry.frames_extracted) / (end_s - start_s);
    }
    return entry;
}

HoldItem& ExtractQueueModel::add_hold(const ExtractOptionsState& options,
                                      HoldKind kind,
                                      int64_t video_duration_ms,
                                      const std::string& created_at) {
    HoldItem item;
    item.id = "hold-" + std::to_string(next_hold_seq_++);
    item.kind = kind;
    item.options = options;
    item.video_duration_ms = video_duration_ms;
    item.created_at = created_at;
    item.label = make_hold_label(options, kind);
    hold_.push_back(std::move(item));
    return hold_.back();
}

bool ExtractQueueModel::move_hold(size_t from_index, int delta) {
    if (from_index >= hold_.size() || delta == 0) return false;
    const int64_t target = static_cast<int64_t>(from_index) + delta;
    if (target < 0 || static_cast<size_t>(target) >= hold_.size()) return false;
    std::swap(hold_[from_index], hold_[static_cast<size_t>(target)]);
    return true;
}

bool ExtractQueueModel::remove_hold(const std::string& id) {
    auto it = std::remove_if(hold_.begin(), hold_.end(), [&](const HoldItem& h) { return h.id == id; });
    if (it == hold_.end()) return false;
    hold_.erase(it, hold_.end());
    return true;
}

void ExtractQueueModel::clear_hold() {
    hold_.clear();
}

size_t ExtractQueueModel::retarget_hold_out_dir(const std::string& new_out_dir) {
    size_t updated = 0;
    for (auto& item : hold_) {
        if (item.options.out_dir != new_out_dir) {
            item.options.out_dir = new_out_dir;
            ++updated;
        }
    }
    return updated;
}

std::optional<HoldItem> ExtractQueueModel::take_hold(const std::string& id) {
    auto it = std::find_if(hold_.begin(), hold_.end(), [&](const HoldItem& h) { return h.id == id; });
    if (it == hold_.end()) return std::nullopt;
    HoldItem copy = std::move(*it);
    hold_.erase(it);
    return copy;
}

std::vector<HoldItem> ExtractQueueModel::take_all_hold() {
    std::vector<HoldItem> out = std::move(hold_);
    hold_.clear();
    return out;
}

void ExtractQueueModel::set_parallel_workers(int workers) {
    parallel_workers_ = std::clamp(workers, 1, 8);
}

size_t ExtractQueueModel::dispatch_limit() const {
    return (execution_mode_ == QueueExecutionMode::Parallel)
               ? static_cast<size_t>(std::clamp(parallel_workers_, 1, 8))
               : 1;
}

std::vector<HoldItem> ExtractQueueModel::take_next_dispatchable(size_t current_active_count) {
    std::vector<HoldItem> out;
    const size_t limit = dispatch_limit();
    if (current_active_count >= limit || hold_.empty()) return out;
    const size_t n = std::min(hold_.size(), limit - current_active_count);
    out.reserve(n);
    for (size_t i = 0; i < n; ++i) {
        out.push_back(std::move(hold_[i]));
    }
    hold_.erase(hold_.begin(), hold_.begin() + static_cast<std::ptrdiff_t>(n));
    return out;
}

bool ExtractQueueModel::is_dismissed(const std::string& id) const {
    return std::find(dismissed_ids_.begin(), dismissed_ids_.end(), id) != dismissed_ids_.end();
}

void ExtractQueueModel::sync_server_jobs(const json_util::JsonValue& jobs_response, double now_epoch_s) {
    const json_util::JsonArray* rows = nullptr;
    if (jobs_response.is_array()) {
        rows = jobs_response.as_array();
    } else if (const auto* j = jobs_response.find("jobs")) {
        rows = j->as_array();
    }
    server_jobs_.clear();
    if (!rows) return;
    for (const auto& row : *rows) {
        if (!row.is_object()) continue;
        ServerJobEntry entry = ServerJobEntry::from_server_json(row, now_epoch_s);
        if (entry.kind != "extract" && entry.kind != "frames") continue;
        server_jobs_.push_back(std::move(entry));
    }
}

std::vector<ServerJobEntry> ExtractQueueModel::active_jobs() const {
    std::vector<ServerJobEntry> out;
    for (const auto& job : server_jobs_) {
        if (job.is_active()) out.push_back(job);
    }
    return out;
}

std::vector<ServerJobEntry> ExtractQueueModel::finished_jobs() const {
    std::vector<ServerJobEntry> out;
    for (const auto& job : server_jobs_) {
        if (job.is_terminal() && !is_dismissed(job.id)) out.push_back(job);
    }
    return out;
}

std::optional<ServerJobEntry> ExtractQueueModel::find_job(const std::string& id) const {
    for (const auto& job : server_jobs_) {
        if (job.id == id) return job;
    }
    return std::nullopt;
}

bool ExtractQueueModel::dismiss_finished_job(const std::string& id) {
    auto job = find_job(id);
    if (!job.has_value() || !job->is_terminal()) return false;
    if (!is_dismissed(id)) dismissed_ids_.push_back(id);
    return true;
}

size_t ExtractQueueModel::clear_finished_jobs() {
    size_t count = 0;
    for (const auto& job : server_jobs_) {
        if (job.is_terminal() && !is_dismissed(job.id)) {
            dismissed_ids_.push_back(job.id);
            ++count;
        }
    }
    return count;
}

std::optional<ExtractOptionsState> ExtractQueueModel::load_config_from_job(const std::string& id) const {
    auto job = find_job(id);
    if (!job.has_value()) return std::nullopt;
    return job->payload_options;
}

json_util::JsonValue ExtractQueueModel::save_state_json() const {
    json_util::JsonObject obj;
    json_util::JsonArray hold_arr;
    for (const auto& item : hold_) hold_arr.push_back(item.to_json());
    obj["hold"] = json_util::JsonValue(std::move(hold_arr));

    json_util::JsonArray dism;
    for (const auto& id : dismissed_ids_) dism.emplace_back(id);
    obj["dismissed_ids"] = json_util::JsonValue(std::move(dism));
    obj["execution_mode"] = to_string(execution_mode_);
    obj["parallel_workers"] = parallel_workers_;
    obj["next_hold_seq"] = static_cast<int64_t>(next_hold_seq_);
    return json_util::JsonValue(std::move(obj));
}

void ExtractQueueModel::load_state_json(const json_util::JsonValue& v) {
    hold_.clear();
    dismissed_ids_.clear();
    if (const auto* arr = v.find("hold"); arr && arr->is_array()) {
        for (const auto& elem : *arr->as_array()) {
            if (elem.is_object()) hold_.push_back(HoldItem::from_json(elem));
        }
    }
    if (const auto* dism = v.find("dismissed_ids"); dism && dism->is_array()) {
        for (const auto& elem : *dism->as_array()) {
            if (elem.is_string()) dismissed_ids_.push_back(elem.as_string());
        }
    }
    if (const auto* mode = v.find("execution_mode")) {
        execution_mode_ = parse_queue_execution_mode(mode->as_string());
    }
    if (const auto* pw = v.find("parallel_workers"); pw && pw->is_number()) {
        set_parallel_workers(static_cast<int>(pw->as_int(2)));
    }
    if (const auto* seq = v.find("next_hold_seq"); seq && seq->is_number()) {
        int64_t s = seq->as_int(1);
        if (s >= 1) next_hold_seq_ = static_cast<uint64_t>(s);
    }
    if (next_hold_seq_ <= hold_.size()) {
        next_hold_seq_ = hold_.size() + 1;
    }
}

}  // namespace rp::dashboard::extract
