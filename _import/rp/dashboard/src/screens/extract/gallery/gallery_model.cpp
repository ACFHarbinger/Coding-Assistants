#include "gallery_model.hpp"

#include "screens/extract/options/options_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <filesystem>
#include <fstream>

namespace rp::dashboard::extract {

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

std::string basename_of(const std::string& path) {
    std::string norm = path;
    for (char& c : norm) {
        if (c == '\\') c = '/';
    }
    while (!norm.empty() && norm.back() == '/') norm.pop_back();
    size_t pos = norm.find_last_of('/');
    return pos == std::string::npos ? norm : norm.substr(pos + 1);
}

std::string csv_escape(const std::string& field) {
    bool needs_quote = false;
    for (char c : field) {
        if (c == ',' || c == '"' || c == '\n' || c == '\r') {
            needs_quote = true;
            break;
        }
    }
    if (!needs_quote) return field;
    std::string out = "\"";
    for (char c : field) {
        if (c == '"') out += "\"\"";
        else out.push_back(c);
    }
    out.push_back('"');
    return out;
}

struct SearchToken {
    bool negated{false};
    std::vector<std::string> alternatives;  // OR alternatives (lowercase)
};

std::vector<SearchToken> tokenize_search(const std::string& query) {
    std::vector<SearchToken> tokens;
    size_t i = 0;
    const size_t n = query.size();
    while (i < n) {
        while (i < n && std::isspace(static_cast<unsigned char>(query[i]))) ++i;
        if (i >= n) break;

        bool neg = false;
        if (query[i] == '-' && i + 1 < n && !std::isspace(static_cast<unsigned char>(query[i + 1]))) {
            neg = true;
            ++i;
        }

        std::string raw;
        if (query[i] == '"') {
            ++i;
            while (i < n && query[i] != '"') {
                raw.push_back(query[i++]);
            }
            if (i < n && query[i] == '"') ++i;
            if (!raw.empty()) {
                tokens.push_back({neg, {to_lower(raw)}});
            }
            continue;
        }

        while (i < n && !std::isspace(static_cast<unsigned char>(query[i]))) {
            raw.push_back(query[i++]);
        }
        if (raw.empty()) continue;

        SearchToken tok;
        tok.negated = neg;
        size_t start = 0;
        while (start <= raw.size()) {
            size_t bar = raw.find('|', start);
            std::string part = (bar == std::string::npos) ? raw.substr(start) : raw.substr(start, bar - start);
            part = to_lower(trim(part));
            if (!part.empty()) tok.alternatives.push_back(std::move(part));
            if (bar == std::string::npos) break;
            start = bar + 1;
        }
        if (!tok.alternatives.empty()) {
            tokens.push_back(std::move(tok));
        }
    }
    return tokens;
}

}  // namespace

std::string GalleryItem::extension() const {
    const std::string base = name.empty() ? basename_of(path) : name;
    const size_t dot = base.find_last_of('.');
    if (dot == std::string::npos || dot + 1 >= base.size()) return "";
    return to_lower(base.substr(dot + 1));
}

int natural_compare(const std::string& a, const std::string& b) {
    size_t i = 0, j = 0;
    while (i < a.size() && j < b.size()) {
        const bool da = std::isdigit(static_cast<unsigned char>(a[i])) != 0;
        const bool db = std::isdigit(static_cast<unsigned char>(b[j])) != 0;
        if (da && db) {
            size_t i_start = i;
            while (i < a.size() && std::isdigit(static_cast<unsigned char>(a[i]))) ++i;
            size_t j_start = j;
            while (j < b.size() && std::isdigit(static_cast<unsigned char>(b[j]))) ++j;

            size_t i_nz = i_start;
            while (i_nz < i && a[i_nz] == '0') ++i_nz;
            size_t j_nz = j_start;
            while (j_nz < j && b[j_nz] == '0') ++j_nz;

            const size_t len_a = i - i_nz;
            const size_t len_b = j - j_nz;
            if (len_a != len_b) return len_a < len_b ? -1 : 1;
            const int cmp = a.compare(i_nz, len_a, b, j_nz, len_b);
            if (cmp != 0) return cmp < 0 ? -1 : 1;
            // Tie-break on leading-zero count (shorter token first)
            if ((i - i_start) != (j - j_start)) return (i - i_start) < (j - j_start) ? -1 : 1;
        } else {
            const unsigned char ca = static_cast<unsigned char>(std::tolower(static_cast<unsigned char>(a[i])));
            const unsigned char cb = static_cast<unsigned char>(std::tolower(static_cast<unsigned char>(b[j])));
            if (ca != cb) return ca < cb ? -1 : 1;
            ++i;
            ++j;
        }
    }
    if (i < a.size()) return 1;
    if (j < b.size()) return -1;
    return 0;
}

std::vector<GalleryItem> parse_run_frames_response(const json_util::JsonValue& v) {
    std::vector<GalleryItem> out;
    const auto* frames = v.find("frames");
    if (!frames || !frames->is_array()) return out;
    const auto& arr = *frames->as_array();
    out.reserve(arr.size());
    for (size_t i = 0; i < arr.size(); ++i) {
        const auto& row = arr[i];
        if (!row.is_object()) continue;
        GalleryItem item;
        item.index = static_cast<int>(i);
        if (const auto* f = row.find("index"); f && f->is_number()) item.index = static_cast<int>(f->as_int(i));
        if (const auto* f = row.find("path")) item.path = f->as_string();
        if (const auto* f = row.find("name"); f && f->is_string() && !f->as_string().empty()) {
            item.name = f->as_string();
        } else {
            item.name = basename_of(item.path);
        }
        item.id = std::to_string(item.index);
        if (const auto* f = row.find("url")) item.url = f->as_string();
        if (const auto* f = row.find("thumb_url")) item.thumb_url = f->as_string();
        if (const auto* f = row.find("t_ms"); f && f->is_number()) item.t_ms = f->as_int(0);
        if (const auto* f = row.find("mode")) item.mode = f->as_string();
        if (const auto* f = row.find("episode")) item.episode = f->as_string();
        item.kind = "image";
        if (item.extension() == "gif") item.kind = "gif";
        else if (item.extension() == "mp4" || item.extension() == "mkv" || item.extension() == "webm") item.kind = "video";
        if (!item.path.empty()) out.push_back(std::move(item));
    }
    return out;
}

std::vector<GalleryItem> parse_outputs_response(const json_util::JsonValue& v) {
    std::vector<GalleryItem> out;
    const auto* items = v.find("items");
    if (!items || !items->is_array()) return out;
    const auto& arr = *items->as_array();
    out.reserve(arr.size());
    for (size_t i = 0; i < arr.size(); ++i) {
        const auto& row = arr[i];
        if (!row.is_object()) continue;
        GalleryItem item;
        item.index = static_cast<int>(i);
        if (const auto* f = row.find("path")) item.path = f->as_string();
        if (const auto* f = row.find("name")) item.name = f->as_string();
        if (item.name.empty()) item.name = basename_of(item.path);
        item.id = item.path.empty() ? item.name : item.path;
        if (const auto* f = row.find("url")) item.url = f->as_string();
        if (const auto* f = row.find("thumb_url")) item.thumb_url = f->as_string();
        if (const auto* f = row.find("t_ms"); f && f->is_number()) item.t_ms = f->as_int(0);
        if (const auto* f = row.find("size"); f && f->is_number()) item.size_bytes = f->as_int(0);
        if (const auto* f = row.find("mtime"); f && f->is_number()) item.mtime = f->as_double(0.0);
        if (const auto* f = row.find("kind")) item.kind = f->as_string();
        if (!item.path.empty()) out.push_back(std::move(item));
    }
    return out;
}

bool matches_gallery_query(const GalleryItem& item, const std::string& query) {
    const auto tokens = tokenize_search(query);
    if (tokens.empty()) return true;

    std::string haystack = to_lower(item.name + " " + item.path + " " + item.mode + " " + item.kind + " " + item.episode);
    if (item.t_ms.has_value()) {
        haystack += " " + format_time_ms(*item.t_ms) + " " + std::to_string(*item.t_ms);
    }

    for (const auto& tok : tokens) {
        bool any_hit = false;
        for (const auto& alt : tok.alternatives) {
            if (haystack.find(alt) != std::string::npos) {
                any_hit = true;
                break;
            }
        }
        if (tok.negated) {
            if (any_hit) return false;
        } else {
            if (!any_hit) return false;
        }
    }
    return true;
}

std::vector<GalleryItem> filter_and_sort_gallery(const std::vector<GalleryItem>& items,
                                                 const std::string& query,
                                                 GallerySortField sort_field,
                                                 bool ascending) {
    std::vector<GalleryItem> out;
    out.reserve(items.size());
    for (const auto& item : items) {
        if (matches_gallery_query(item, query)) out.push_back(item);
    }

    std::stable_sort(out.begin(), out.end(), [&](const GalleryItem& a, const GalleryItem& b) {
        int cmp = 0;
        switch (sort_field) {
            case GallerySortField::Name:
                cmp = natural_compare(a.name, b.name);
                break;
            case GallerySortField::Time: {
                const int64_t ta = a.t_ms.value_or(-1);
                const int64_t tb = b.t_ms.value_or(-1);
                if (ta != tb) cmp = ta < tb ? -1 : 1;
                else cmp = natural_compare(a.name, b.name);
                break;
            }
            case GallerySortField::Date:
                if (a.mtime != b.mtime) cmp = a.mtime < b.mtime ? -1 : 1;
                else cmp = natural_compare(a.name, b.name);
                break;
            case GallerySortField::Size:
                if (a.size_bytes != b.size_bytes) cmp = a.size_bytes < b.size_bytes ? -1 : 1;
                else cmp = natural_compare(a.name, b.name);
                break;
            case GallerySortField::Extension: {
                const std::string ea = a.extension();
                const std::string eb = b.extension();
                if (ea != eb) cmp = ea < eb ? -1 : 1;
                else cmp = natural_compare(a.name, b.name);
                break;
            }
        }
        return ascending ? (cmp < 0) : (cmp > 0);
    });
    return out;
}

void GallerySelectionState::apply_click(const std::vector<GalleryItem>& visible,
                                        size_t clicked_index,
                                        bool ctrl_held,
                                        bool shift_held) {
    if (clicked_index >= visible.size()) return;
    const std::string& cid = visible[clicked_index].id;
    focused_id = cid;

    if (shift_held && !anchor_id.empty()) {
        size_t anchor_idx = visible.size();
        for (size_t i = 0; i < visible.size(); ++i) {
            if (visible[i].id == anchor_id) {
                anchor_idx = i;
                break;
            }
        }
        if (anchor_idx < visible.size()) {
            if (!ctrl_held) selected_ids.clear();
            const size_t lo = std::min(anchor_idx, clicked_index);
            const size_t hi = std::max(anchor_idx, clicked_index);
            for (size_t i = lo; i <= hi; ++i) selected_ids.insert(visible[i].id);
            return;
        }
    }

    if (ctrl_held) {
        if (selected_ids.count(cid)) selected_ids.erase(cid);
        else selected_ids.insert(cid);
        anchor_id = cid;
        return;
    }

    selected_ids.clear();
    selected_ids.insert(cid);
    anchor_id = cid;
}

void GallerySelectionState::select_all(const std::vector<GalleryItem>& visible) {
    selected_ids.clear();
    for (const auto& item : visible) selected_ids.insert(item.id);
    if (!visible.empty() && focused_id.empty()) focused_id = visible.front().id;
}

void GallerySelectionState::clear() {
    selected_ids.clear();
    anchor_id.clear();
}

void GallerySelectionState::invert(const std::vector<GalleryItem>& visible) {
    std::set<std::string> next;
    for (const auto& item : visible) {
        if (!selected_ids.count(item.id)) next.insert(item.id);
    }
    selected_ids = std::move(next);
}

void GallerySelectionState::apply_marquee(const std::vector<GalleryItem>& visible,
                                          const std::vector<size_t>& hit_indices,
                                          bool additive) {
    if (!additive) selected_ids.clear();
    for (size_t idx : hit_indices) {
        if (idx < visible.size()) {
            selected_ids.insert(visible[idx].id);
            focused_id = visible[idx].id;
        }
    }
    if (!hit_indices.empty() && hit_indices.front() < visible.size()) {
        anchor_id = visible[hit_indices.front()].id;
    }
}

std::optional<size_t> GallerySelectionState::move_focus(const std::vector<GalleryItem>& visible,
                                                        int delta,
                                                        bool extend_selection) {
    if (visible.empty()) return std::nullopt;
    size_t cur = 0;
    bool found = false;
    for (size_t i = 0; i < visible.size(); ++i) {
        if (visible[i].id == focused_id) {
            cur = i;
            found = true;
            break;
        }
    }
    int64_t next_idx = found ? (static_cast<int64_t>(cur) + delta) : 0;
    next_idx = std::clamp<int64_t>(next_idx, 0, static_cast<int64_t>(visible.size()) - 1);
    const size_t target = static_cast<size_t>(next_idx);
    if (extend_selection) {
        if (anchor_id.empty()) anchor_id = visible[cur].id;
        apply_click(visible, target, false, true);
    } else {
        apply_click(visible, target, false, false);
    }
    return target;
}

std::vector<GalleryItem> GallerySelectionState::selected_items(const std::vector<GalleryItem>& all) const {
    std::vector<GalleryItem> out;
    for (const auto& item : all) {
        if (selected_ids.count(item.id)) out.push_back(item);
    }
    return out;
}

RenameResult rename_frame_file(const std::string& current_path, const std::string& new_filename) {
    const std::string clean_name = trim(new_filename);
    if (clean_name.empty()) {
        return {false, "", "New filename cannot be empty."};
    }
    if (clean_name.find('/') != std::string::npos || clean_name.find('\\') != std::string::npos ||
        clean_name == "." || clean_name == ".." || clean_name.find("..") != std::string::npos) {
        return {false, "", "New filename must stay in the same folder (no path separators or '..')."};
    }

    namespace fs = std::filesystem;
    std::error_code ec;
    const fs::path src(current_path);
    if (!fs::exists(src, ec) || ec || !fs::is_regular_file(src, ec)) {
        return {false, "", "Source file does not exist."};
    }

    const std::string dir_err = validate_extract_output_dir(src.parent_path().string());
    if (!dir_err.empty()) {
        return {false, "", dir_err};
    }

    const fs::path dst = src.parent_path() / clean_name;
    if (dst == src) {
        return {true, dst.string(), ""};
    }
    if (fs::exists(dst, ec)) {
        return {false, "", "A file named '" + clean_name + "' already exists (refusing to overwrite)."};
    }

    fs::rename(src, dst, ec);
    if (ec) {
        return {false, "", "Rename failed: " + ec.message()};
    }
    return {true, dst.string(), ""};
}

CopyToFolderResult copy_frames_to_folder(const std::vector<std::string>& source_paths,
                                         const std::string& dest_dir) {
    CopyToFolderResult result;
    const std::string clean_dest = trim(dest_dir);
    if (clean_dest.empty()) {
        result.error = "Destination folder is required.";
        return result;
    }
    const std::string dir_err = validate_extract_output_dir(clean_dest);
    if (!dir_err.empty()) {
        result.error = dir_err;
        return result;
    }

    namespace fs = std::filesystem;
    std::error_code ec;
    const fs::path dst_root(clean_dest);
    fs::create_directories(dst_root, ec);
    if (ec || !fs::is_directory(dst_root, ec)) {
        result.error = "Could not open or create destination folder: " + ec.message();
        return result;
    }

    for (const auto& raw_src : source_paths) {
        const fs::path src(raw_src);
        std::error_code file_ec;
        if (!fs::exists(src, file_ec) || !fs::is_regular_file(src, file_ec)) {
            result.failed.emplace_back(raw_src, "source file not found");
            continue;
        }
        const std::string stem = src.stem().string();
        const std::string ext = src.extension().string();
        fs::path target = dst_root / src.filename();
        int suffix = 1;
        while (fs::exists(target, file_ec)) {
            target = dst_root / (stem + "_" + std::to_string(suffix++) + ext);
        }
        fs::copy_file(src, target, fs::copy_options::none, file_ec);
        if (file_ec) {
            result.failed.emplace_back(raw_src, file_ec.message());
        } else {
            result.copied_paths.push_back(target.string());
        }
    }
    return result;
}

bool export_paths_list(const std::vector<GalleryItem>& items,
                       const std::string& out_file,
                       bool as_csv,
                       std::string* error) {
    const std::string clean_out = trim(out_file);
    if (clean_out.empty()) {
        if (error) *error = "Output file path is required.";
        return false;
    }
    namespace fs = std::filesystem;
    const std::string dir_err = validate_extract_output_dir(fs::path(clean_out).parent_path().string());
    if (!dir_err.empty()) {
        if (error) *error = dir_err;
        return false;
    }

    std::ofstream fh(clean_out, std::ios::binary | std::ios::trunc);
    if (!fh) {
        if (error) *error = "Failed to open output file for writing.";
        return false;
    }

    if (as_csv) {
        fh << "index,name,path,t_ms,mode,size_bytes\n";
        for (const auto& item : items) {
            fh << item.index << ','
               << csv_escape(item.name) << ','
               << csv_escape(item.path) << ','
               << (item.t_ms.has_value() ? std::to_string(*item.t_ms) : "") << ','
               << csv_escape(item.mode) << ','
               << item.size_bytes << '\n';
        }
    } else {
        for (const auto& item : items) {
            fh << item.path << '\n';
        }
    }

    if (!fh.good()) {
        if (error) *error = "Failed while writing export list.";
        return false;
    }
    return true;
}

json_util::JsonValue build_delete_payload(const std::vector<std::string>& paths) {
    json_util::JsonArray arr;
    for (const auto& p : paths) {
        if (!p.empty()) arr.emplace_back(p);
    }
    json_util::JsonObject obj;
    obj["paths"] = json_util::JsonValue(std::move(arr));
    return json_util::JsonValue(std::move(obj));
}

DeleteSummary parse_delete_response(const json_util::JsonValue& response) {
    DeleteSummary summary;
    if (const auto* td = response.find("trash_dir")) summary.trash_dir = td->as_string();
    if (const auto* moved = response.find("moved"); moved && moved->is_array()) {
        for (const auto& m : *moved->as_array()) {
            if (m.is_string()) {
                summary.moved.push_back(m.as_string());
            } else if (m.is_object()) {
                if (const auto* p = m.find("path"); p && p->is_string()) {
                    summary.moved.push_back(p->as_string());
                }
            }
        }
    }
    if (const auto* skipped = response.find("skipped"); skipped && skipped->is_array()) {
        for (const auto& s : *skipped->as_array()) {
            if (!s.is_object()) continue;
            const auto* p = s.find("path");
            const auto* r = s.find("reason");
            summary.skipped.emplace_back(p ? p->as_string() : "", r ? r->as_string() : "skipped");
        }
    }
    summary.partial_failure = !summary.skipped.empty();
    if (summary.skipped.empty()) {
        summary.message = "Moved " + std::to_string(summary.moved.size()) + " file(s) to trash.";
    } else {
        summary.message = "Partial Deletion Failure: moved " + std::to_string(summary.moved.size()) +
                          ", skipped " + std::to_string(summary.skipped.size()) + " file(s).";
    }
    return summary;
}

std::string build_stitch_inputs_param(const std::string& run_id,
                                      const std::vector<GalleryItem>& selected) {
    if (selected.empty()) return "";
    const std::string clean_run = trim(run_id);
    if (!clean_run.empty()) {
        std::string tokens;
        for (const auto& item : selected) {
            if (item.id.empty()) continue;
            if (!tokens.empty()) tokens.push_back(',');
            tokens += item.id;
        }
        if (!tokens.empty()) return clean_run + ":" + tokens;
    }
    std::string paths;
    for (const auto& item : selected) {
        if (item.path.empty()) continue;
        if (!paths.empty()) paths.push_back(',');
        paths += item.path;
    }
    return paths;
}

void LightboxState::open(size_t index, size_t count) {
    total_count = count;
    current_index = count == 0 ? 0 : std::min(index, count - 1);
    zoom = 1.0;
    fit_to_view = true;
    rotation_deg = 0;
}

void LightboxState::next() {
    if (total_count == 0) return;
    current_index = (current_index + 1) % total_count;
}

void LightboxState::prev() {
    if (total_count == 0) return;
    current_index = (current_index == 0) ? (total_count - 1) : (current_index - 1);
}

void LightboxState::zoom_in() {
    fit_to_view = false;
    zoom = std::clamp(zoom * 1.25, 0.1, 16.0);
}

void LightboxState::zoom_out() {
    fit_to_view = false;
    zoom = std::clamp(zoom / 1.25, 0.1, 16.0);
}

void LightboxState::zoom_1_to_1() {
    fit_to_view = false;
    zoom = 1.0;
}

void LightboxState::zoom_fit() {
    fit_to_view = true;
    zoom = 1.0;
}

void LightboxState::rotate_cw() {
    rotation_deg = (rotation_deg + 90) % 360;
}

void LightboxState::rotate_ccw() {
    rotation_deg = (rotation_deg + 270) % 360;
}

void LightboxState::toggle_fullscreen() {
    fullscreen = !fullscreen;
}

}  // namespace rp::dashboard::extract
