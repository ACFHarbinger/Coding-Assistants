#include "recents_model.hpp"

#include <algorithm>
#include <cctype>
#include <filesystem>

namespace rp::dashboard::extract {

namespace {

std::string to_lower(std::string s) {
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

std::string short_timestamp(const std::string& raw) {
    if (raw.size() >= 16) {
        std::string out = raw.substr(0, 16);
        for (char& c : out) {
            if (c == 'T') c = ' ';
        }
        return out;
    }
    return raw.empty() ? "recent" : raw;
}

std::string upper_mode(const RecentEntry& e) {
    switch (e.kind) {
        case RecentRunKind::Snapshot: return "SNAPSHOT";
        case RecentRunKind::Gif: return "GIF";
        case RecentRunKind::Mp4: return "MP4";
        case RecentRunKind::Extract: {
            std::string m = to_string(e.options.mode);
            for (char& c : m) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
            return m;
        }
    }
    return "EXTRACT";
}

}  // namespace

std::string to_string(RecentRunKind kind) {
    switch (kind) {
        case RecentRunKind::Extract: return "extract";
        case RecentRunKind::Snapshot: return "snapshot";
        case RecentRunKind::Gif: return "gif";
        case RecentRunKind::Mp4: return "mp4";
    }
    return "extract";
}

RecentRunKind parse_recent_kind(const std::string& raw) {
    const std::string low = to_lower(raw);
    if (low == "snapshot") return RecentRunKind::Snapshot;
    if (low == "gif") return RecentRunKind::Gif;
    if (low == "mp4") return RecentRunKind::Mp4;
    return RecentRunKind::Extract;
}

std::string format_recent_label(size_t one_based_index, const RecentEntry& entry) {
    const std::string idx = "#" + std::to_string(one_based_index);
    const std::string ts = "[" + short_timestamp(entry.saved_at) + "]";
    const std::string video = stem_from_path(entry.options.source);
    std::string span;
    if (entry.kind == RecentRunKind::Snapshot) {
        span = "Snapshot @ " + format_time_ms(entry.snapshot_t_ms);
    } else if (entry.options.range.has_value() && entry.options.range->valid()) {
        span = format_time_ms(entry.options.range->start_ms) + " - " +
               format_time_ms(entry.options.range->end_ms);
    } else {
        span = "Full";
    }
    return idx + " " + ts + " " + video + " (" + span + ") [" + upper_mode(entry) + "]";
}

json_util::JsonValue RecentEntry::to_json() const {
    json_util::JsonObject obj;
    obj["id"] = id;
    obj["kind"] = to_string(kind);
    obj["saved_at"] = saved_at;
    obj["snapshot_t_ms"] = snapshot_t_ms;
    obj["video_duration_ms"] = video_duration_ms;
    obj["options"] = options.to_json();
    return json_util::JsonValue(std::move(obj));
}

RecentEntry RecentEntry::from_json(const json_util::JsonValue& v) {
    RecentEntry e;
    if (const auto* f = v.find("id")) e.id = f->as_string();
    if (const auto* f = v.find("kind")) e.kind = parse_recent_kind(f->as_string());
    if (const auto* f = v.find("saved_at")) e.saved_at = f->as_string();
    if (const auto* f = v.find("snapshot_t_ms")) e.snapshot_t_ms = f->as_int(0);
    if (const auto* f = v.find("video_duration_ms")) e.video_duration_ms = f->as_int(0);
    if (const auto* f = v.find("options")) e.options = ExtractOptionsState::from_json(*f);
    return e;
}

bool RecentsModel::default_exists(const std::string& path) {
    if (path.empty()) return false;
    std::error_code ec;
    return std::filesystem::exists(std::filesystem::path(path), ec) && !ec;
}

bool RecentsModel::same_signature(const RecentEntry& a, const RecentEntry& b) {
    if (a.kind != b.kind) return false;
    if (a.options.source != b.options.source) return false;
    if (a.kind == RecentRunKind::Snapshot) {
        return a.snapshot_t_ms == b.snapshot_t_ms && a.options.size == b.options.size &&
               a.options.vertical == b.options.vertical;
    }
    const bool a_has = a.options.range.has_value() && a.options.range->valid();
    const bool b_has = b.options.range.has_value() && b.options.range->valid();
    if (a_has != b_has) return false;
    if (a_has && (a.options.range->start_ms != b.options.range->start_ms ||
                  a.options.range->end_ms != b.options.range->end_ms)) {
        return false;
    }
    return a.options.mode == b.options.mode && a.options.interval == b.options.interval &&
           a.options.size == b.options.size && a.options.vertical == b.options.vertical &&
           a.options.out_dir == b.options.out_dir;
}

RecentEntry& RecentsModel::record(RecentRunKind kind,
                                  const ExtractOptionsState& options,
                                  const ExtractSettings& settings,
                                  const std::string& saved_at,
                                  int64_t snapshot_t_ms,
                                  int64_t video_duration_ms) {
    RecentEntry entry;
    entry.id = "recent-" + std::to_string(next_seq_++);
    entry.kind = kind;
    entry.saved_at = saved_at;
    entry.snapshot_t_ms = snapshot_t_ms;
    entry.video_duration_ms = video_duration_ms;
    entry.options = options;

    entries_.erase(
        std::remove_if(entries_.begin(), entries_.end(),
                       [&](const RecentEntry& existing) { return same_signature(existing, entry); }),
        entries_.end());

    entries_.insert(entries_.begin(), std::move(entry));
    apply_limit(settings.recents_limit);
    return entries_.front();
}

void RecentsModel::apply_limit(int recents_limit) {
    const size_t cap = static_cast<size_t>(std::clamp(recents_limit, 1, 100));
    if (entries_.size() > cap) {
        entries_.resize(cap);
    }
}

bool RecentsModel::remove(const std::string& id) {
    auto it = std::remove_if(entries_.begin(), entries_.end(), [&](const RecentEntry& e) { return e.id == id; });
    if (it == entries_.end()) return false;
    entries_.erase(it, entries_.end());
    return true;
}

void RecentsModel::clear() {
    entries_.clear();
}

std::optional<LoadedRecentConfig> RecentsModel::load_config(const std::string& id) const {
    auto it = std::find_if(entries_.begin(), entries_.end(), [&](const RecentEntry& e) { return e.id == id; });
    if (it == entries_.end()) return std::nullopt;
    LoadedRecentConfig out;
    out.options = it->options;
    if (it->kind == RecentRunKind::Snapshot) {
        out.seek_to_ms = it->snapshot_t_ms;
    } else if (it->options.range.has_value() && it->options.range->valid()) {
        out.seek_to_ms = it->options.range->start_ms;
    }
    return out;
}

RecentPickResult RecentsModel::pick_n_most_recent(
    size_t count,
    const std::function<bool(const std::string&)>& exists_fn) const {
    const auto check = exists_fn ? exists_fn : std::function<bool(const std::string&)>(default_exists);
    RecentPickResult res;
    const size_t limit = std::min(count, entries_.size());
    for (size_t i = 0; i < limit; ++i) {
        if (check(entries_[i].options.source)) {
            res.picked.push_back(entries_[i]);
        } else {
            ++res.skipped_missing;
        }
    }
    if (res.skipped_missing > 0) {
        res.notice = "Skipped " + std::to_string(res.skipped_missing) + " (source video missing)";
    }
    return res;
}

RecentPickResult RecentsModel::pick_single(
    const std::string& id,
    const std::function<bool(const std::string&)>& exists_fn) const {
    const auto check = exists_fn ? exists_fn : std::function<bool(const std::string&)>(default_exists);
    RecentPickResult res;
    auto it = std::find_if(entries_.begin(), entries_.end(), [&](const RecentEntry& e) { return e.id == id; });
    if (it == entries_.end()) return res;
    if (check(it->options.source)) {
        res.picked.push_back(*it);
    } else {
        res.skipped_missing = 1;
        res.notice = "Skipped 1 (source video missing)";
    }
    return res;
}

json_util::JsonValue RecentsModel::save_json() const {
    json_util::JsonObject obj;
    json_util::JsonArray arr;
    for (const auto& e : entries_) arr.push_back(e.to_json());
    obj["entries"] = json_util::JsonValue(std::move(arr));
    obj["next_seq"] = static_cast<int64_t>(next_seq_);
    return json_util::JsonValue(std::move(obj));
}

void RecentsModel::load_json(const json_util::JsonValue& v, int recents_limit) {
    entries_.clear();
    if (const auto* arr = v.find("entries"); arr && arr->is_array()) {
        for (const auto& elem : *arr->as_array()) {
            if (elem.is_object()) entries_.push_back(RecentEntry::from_json(elem));
        }
    }
    if (const auto* seq = v.find("next_seq"); seq && seq->is_number()) {
        int64_t s = seq->as_int(1);
        if (s >= 1) next_seq_ = static_cast<uint64_t>(s);
    }
    if (next_seq_ <= entries_.size()) next_seq_ = entries_.size() + 1;
    apply_limit(recents_limit);
}

}  // namespace rp::dashboard::extract
