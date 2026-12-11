#include "media_core_model.hpp"

#include <algorithm>
#include <cctype>

namespace rp::dashboard::media {

namespace {

std::string to_lower(std::string s) {
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

std::string trim(const std::string& s) {
    size_t b = 0;
    while (b < s.size() && std::isspace(static_cast<unsigned char>(s[b]))) ++b;
    size_t e = s.size();
    while (e > b && std::isspace(static_cast<unsigned char>(s[e - 1]))) --e;
    return s.substr(b, e - b);
}

std::string join_rel(const std::string& base, const std::string& child) {
    if (base.empty()) return child;
    if (child.empty()) return base;
    return base + "/" + child;
}

}  // namespace

std::vector<std::string> all_media_root_ids() {
    return {"clips", "concepts", "ui", "models", "art_models", "outfits"};
}

bool is_known_media_root(const std::string& root) {
    const auto all = all_media_root_ids();
    return std::find(all.begin(), all.end(), root) != all.end();
}

bool is_external_media_root(const std::string& root) {
    return root == "outfits";
}

bool is_valid_media_segment(const std::string& seg) {
    // Matches control/src/dashboard/review/media.py _PART = ^[A-Za-z0-9][A-Za-z0-9._ ()-]{0,120}$
    if (seg.empty() || seg.size() > 121) return false;
    if (!std::isalnum(static_cast<unsigned char>(seg[0]))) return false;
    for (size_t i = 1; i < seg.size(); ++i) {
        unsigned char c = static_cast<unsigned char>(seg[i]);
        if (!(std::isalnum(c) || c == '.' || c == '_' || c == ' ' || c == '(' || c == ')' || c == '-')) {
            return false;
        }
    }
    return true;
}

std::optional<std::string> sanitize_media_path(const std::string& root, const std::string& rel) {
    if (!is_known_media_root(root)) return std::nullopt;
    std::string norm = rel;
    for (char& c : norm) {
        if (c == '\\') c = '/';
    }
    std::vector<std::string> parts;
    size_t start = 0;
    while (start <= norm.size()) {
        size_t slash = norm.find('/', start);
        std::string seg = (slash == std::string::npos) ? norm.substr(start) : norm.substr(start, slash - start);
        if (!seg.empty()) {
            if (!is_valid_media_segment(seg)) return std::nullopt;
            parts.push_back(std::move(seg));
        }
        if (slash == std::string::npos) break;
        start = slash + 1;
    }
    if (is_external_media_root(root) && !parts.empty()) {
        if (parts[0] != "curated" && parts[0] != "batches") return std::nullopt;
    }
    std::string out;
    for (size_t i = 0; i < parts.size(); ++i) {
        if (i > 0) out.push_back('/');
        out += parts[i];
    }
    return out;
}

MediaKind classify_media_extension(const std::string& filename_or_ext) {
    std::string ext = to_lower(filename_or_ext);
    const size_t dot = ext.find_last_of('.');
    if (dot != std::string::npos) ext = ext.substr(dot);
    if (ext == ".mp4" || ext == ".webm" || ext == ".ogv") return MediaKind::Video;
    if (ext == ".png" || ext == ".jpg" || ext == ".jpeg" || ext == ".webp" || ext == ".svg") return MediaKind::Image;
    if (ext == ".glb") return MediaKind::Model;
    return MediaKind::Other;
}

std::string to_string(MediaKind kind) {
    switch (kind) {
        case MediaKind::Video: return "video";
        case MediaKind::Image: return "image";
        case MediaKind::Model: return "model";
        case MediaKind::Other: return "other";
    }
    return "other";
}

MediaKind parse_media_kind(const std::string& raw) {
    const std::string low = to_lower(trim(raw));
    if (low == "video") return MediaKind::Video;
    if (low == "image") return MediaKind::Image;
    if (low == "model") return MediaKind::Model;
    return MediaKind::Other;
}

std::string media_item_key(const std::string& worktree, const std::string& rel_path) {
    return worktree.empty() ? rel_path : (worktree + "::" + rel_path);
}

std::string MediaFileEntry::scoped_key() const {
    return media_item_key(worktree, rel_path);
}

std::string MediaVerdict::scoped_key() const {
    return media_item_key(worktree, path);
}

std::string media_roots_url() { return "/media"; }

std::string media_list_url(const std::string& root, const std::string& rel, const std::string& worktree) {
    std::string url = "/media/list?root=" + rp::dashboard::json_util::url_encode(root);
    if (!rel.empty()) url += "&dir=" + rp::dashboard::json_util::url_encode(rel);
    if (!worktree.empty()) url += "&worktree=" + rp::dashboard::json_util::url_encode(worktree);
    return url;
}

std::string media_file_url(const std::string& root, const std::string& rel, const std::string& worktree) {
    std::string url = "/media/file?root=" + rp::dashboard::json_util::url_encode(root) +
                      "&path=" + rp::dashboard::json_util::url_encode(rel);
    if (!worktree.empty()) url += "&worktree=" + rp::dashboard::json_util::url_encode(worktree);
    return url;
}

std::string media_info_url(const std::string& root, const std::string& rel, const std::string& worktree) {
    std::string url = "/media/info?root=" + rp::dashboard::json_util::url_encode(root) +
                      "&path=" + rp::dashboard::json_util::url_encode(rel);
    if (!worktree.empty()) url += "&worktree=" + rp::dashboard::json_util::url_encode(worktree);
    return url;
}

std::string media_unreviewed_url(const std::string& worktree) {
    if (worktree.empty()) return "/media/unreviewed";
    return "/media/unreviewed?worktree=" + rp::dashboard::json_util::url_encode(worktree);
}

std::string media_verdicts_url(const std::string& root) {
    if (root.empty()) return "/media/verdicts";
    return "/media/verdicts?root=" + rp::dashboard::json_util::url_encode(root);
}

std::string media_seen_path() { return "/media/seen"; }
std::string media_seen_dir_path() { return "/media/seen/dir"; }
std::string media_verdict_path() { return "/media/verdict"; }

bool is_valid_verdict_value(const std::string& verdict) {
    const std::string low = to_lower(trim(verdict));
    return low == "keep" || low == "maybe" || low == "reject";
}

JsonValue build_media_seen_payload(const std::string& root,
                                   const std::string& rel,
                                   const std::string& worktree) {
    JsonObject obj;
    obj["root"] = root;
    obj["path"] = rel;
    if (!worktree.empty()) obj["worktree"] = worktree;
    return JsonValue(std::move(obj));
}

JsonValue build_media_seen_dir_payload(const std::string& root,
                                       const std::string& dir,
                                       bool recursive,
                                       const std::string& worktree) {
    JsonObject obj;
    obj["root"] = root;
    obj["dir"] = dir;
    obj["recursive"] = recursive;
    if (!worktree.empty()) obj["worktree"] = worktree;
    return JsonValue(std::move(obj));
}

JsonValue build_media_verdict_payload(const std::string& root,
                                      const std::string& rel,
                                      const std::string& verdict,
                                      const std::string& note,
                                      std::optional<int> score,
                                      bool watched,
                                      const std::string& worktree) {
    JsonObject obj;
    obj["root"] = root;
    obj["path"] = rel;
    obj["verdict"] = to_lower(trim(verdict));
    obj["note"] = note;
    obj["watched_all"] = watched;
    if (score.has_value()) obj["score"] = std::clamp(*score, 0, 4);
    if (!worktree.empty()) obj["worktree"] = worktree;
    return JsonValue(std::move(obj));
}

std::vector<MediaRootStatus> parse_media_roots(const JsonValue& v) {
    std::vector<MediaRootStatus> out;
    const auto* arr = v.find("roots");
    if (!arr || !arr->is_array()) return out;
    for (const auto& elem : *arr->as_array()) {
        if (!elem.is_object()) continue;
        MediaRootStatus st;
        if (const auto* f = elem.find("id")) st.id = f->as_string();
        if (const auto* f = elem.find("present")) st.present = f->as_bool(false);
        if (!st.id.empty()) out.push_back(std::move(st));
    }
    return out;
}

MediaDirListing parse_media_listing(const JsonValue& v) {
    MediaDirListing out;
    if (const auto* f = v.find("root")) out.root = f->as_string();
    if (const auto* f = v.find("path")) out.path = f->as_string();
    if (const auto* f = v.find("truncated")) out.truncated = f->as_bool(false);
    if (const auto* f = v.find("worktree")) out.worktree = f->as_string();
    if (const auto* dirs = v.find("dirs"); dirs && dirs->is_array()) {
        for (const auto& d : *dirs->as_array()) {
            if (d.is_string()) out.dirs.push_back(d.as_string());
        }
    }
    if (const auto* files = v.find("files"); files && files->is_array()) {
        for (const auto& elem : *files->as_array()) {
            if (!elem.is_object()) continue;
            MediaFileEntry entry;
            entry.root = out.root;
            entry.dir = out.path;
            if (const auto* f = elem.find("name")) entry.name = f->as_string();
            entry.rel_path = join_rel(out.path, entry.name);
            if (const auto* f = elem.find("kind")) entry.kind = parse_media_kind(f->as_string());
            else entry.kind = classify_media_extension(entry.name);
            if (const auto* f = elem.find("size")) entry.size_bytes = f->as_int(0);
            if (const auto* f = elem.find("mtime")) entry.mtime = f->as_int(0);
            if (const auto* f = elem.find("has_record")) entry.has_record = f->as_bool(false);
            if (const auto* f = elem.find("reviewed")) entry.reviewed = f->as_bool(false);
            if (const auto* f = elem.find("seen")) entry.seen = f->as_bool(false);
            if (const auto* f = elem.find("worktree"); f && f->is_string()) entry.worktree = f->as_string();
            else entry.worktree = out.worktree;
            if (!entry.name.empty()) out.files.push_back(std::move(entry));
        }
    }
    return out;
}

MediaFileInfo parse_media_info(const JsonValue& v) {
    MediaFileInfo info;
    if (const auto* f = v.find("root")) info.root = f->as_string();
    if (const auto* f = v.find("path")) info.path = f->as_string();
    if (const auto* f = v.find("kind")) info.kind = f->as_string();
    if (const auto* f = v.find("size")) info.size_bytes = f->as_int(0);
    if (const auto* f = v.find("mtime")) info.mtime = f->as_int(0);
    if (const auto* f = v.find("record"); f && !f->is_null()) {
        info.has_record = true;
        info.record = *f;
    }
    return info;
}

std::vector<MediaVerdict> parse_media_verdicts(const JsonValue& v) {
    std::vector<MediaVerdict> out;
    const auto* container = v.find("verdicts");
    if (!container) return out;

    auto read_one = [](const JsonValue& row, const std::string& fallback_key) {
        MediaVerdict mv;
        if (const auto* f = row.find("root")) mv.root = f->as_string();
        if (const auto* f = row.find("path")) mv.path = f->as_string();
        if (mv.path.empty()) mv.path = fallback_key;
        if (const auto* f = row.find("worktree")) mv.worktree = f->as_string();
        if (const auto* f = row.find("verdict")) mv.verdict = f->as_string();
        if (const auto* f = row.find("score"); f && f->is_number()) mv.score = static_cast<int>(f->as_int());
        if (const auto* f = row.find("note")) mv.note = f->as_string();
        if (const auto* f = row.find("watched")) mv.watched = f->as_bool(false);
        if (const auto* f = row.find("created")) mv.created = f->as_string();
        return mv;
    };

    if (const auto* arr = container->as_array()) {
        for (const auto& elem : *arr) {
            if (elem.is_object()) out.push_back(read_one(elem, ""));
        }
    } else if (const auto* obj = container->as_object()) {
        for (const auto& [k, elem] : *obj) {
            if (elem.is_object()) out.push_back(read_one(elem, k));
        }
    }
    return out;
}

std::map<std::string, int> parse_media_unreviewed(const JsonValue& v) {
    std::map<std::string, int> out;
    const auto* counts = v.find("counts");
    const JsonObject* obj = (counts && counts->is_object()) ? counts->as_object() : v.as_object();
    if (!obj) return out;
    for (const auto& [k, val] : *obj) {
        if (val.is_number()) out[k] = static_cast<int>(val.as_int(0));
    }
    return out;
}

MediaSeenDirResult parse_media_seen_dir(const JsonValue& v) {
    MediaSeenDirResult r;
    if (const auto* f = v.find("files")) r.files = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("folders")) r.folders = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("marked")) r.marked = static_cast<int>(f->as_int(0));
    return r;
}

namespace {

std::string elide_ascii_middle(const std::string& text, std::size_t max_chars) {
    if (text.size() <= max_chars) return text;
    if (max_chars <= 3) return text.substr(0, max_chars);
    const std::size_t keep = max_chars - 3;
    const std::size_t left = keep / 2;
    const std::size_t right = keep - left;
    return text.substr(0, left) + "..." + text.substr(text.size() - right);
}

}  // namespace

std::string format_showing_count(std::size_t shown, std::size_t total, const std::string& noun) {
    return "Showing " + std::to_string(shown) + " of " + std::to_string(total) + " " + noun;
}

std::string media_empty_sentence(std::size_t total_files, bool filter_active) {
    if (total_files == 0) {
        return "This folder has no files. Open another folder, or press Refresh.";
    }
    if (filter_active) {
        return "No files match this filter. Clear the filter to see the rest of the folder.";
    }
    return {};
}

std::string media_path_label(const std::string& root, const std::string& dir) {
    if (dir.empty()) return root + " /";
    return root + " / " + dir;
}

std::string elide_media_path(const std::string& root, const std::string& dir, std::size_t max_chars) {
    const std::string full = media_path_label(root, dir);
    if (full.size() <= max_chars) return full;
    std::string leaf = dir;
    const std::size_t slash = dir.find_last_of('/');
    if (slash != std::string::npos) leaf = dir.substr(slash + 1);
    const std::string sep = " / … / ";
    if (root.size() + sep.size() + leaf.size() <= max_chars) return root + sep + leaf;
    const std::size_t overhead = root.size() + sep.size();
    if (overhead >= max_chars) return elide_ascii_middle(full, max_chars);
    return root + sep + elide_ascii_middle(leaf, max_chars - overhead);
}

std::vector<MediaFileEntry> filter_media_files(const std::vector<MediaFileEntry>& files,
                                               std::optional<MediaKind> kind_filter,
                                               bool unreviewed_only,
                                               const std::string& query) {
    const std::string q = to_lower(trim(query));
    std::vector<MediaFileEntry> out;
    for (const auto& f : files) {
        if (kind_filter.has_value() && f.kind != *kind_filter) continue;
        if (unreviewed_only && (f.reviewed || f.seen)) continue;
        if (!q.empty() && to_lower(f.name).find(q) == std::string::npos &&
            to_lower(f.rel_path).find(q) == std::string::npos) {
            continue;
        }
        out.push_back(f);
    }
    return out;
}

}  // namespace rp::dashboard::media
