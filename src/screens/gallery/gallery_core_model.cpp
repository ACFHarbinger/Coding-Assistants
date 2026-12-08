#include "gallery_core_model.hpp"

#include <algorithm>
#include <cctype>

namespace rp::dashboard::gallery {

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

int natural_cmp(const std::string& a, const std::string& b) {
    size_t i = 0, j = 0;
    while (i < a.size() && j < b.size()) {
        const bool da = std::isdigit(static_cast<unsigned char>(a[i])) != 0;
        const bool db = std::isdigit(static_cast<unsigned char>(b[j])) != 0;
        if (da && db) {
            size_t i0 = i, j0 = j;
            while (i < a.size() && std::isdigit(static_cast<unsigned char>(a[i]))) ++i;
            while (j < b.size() && std::isdigit(static_cast<unsigned char>(b[j]))) ++j;
            size_t inz = i0, jnz = j0;
            while (inz < i && a[inz] == '0') ++inz;
            while (jnz < j && b[jnz] == '0') ++jnz;
            if ((i - inz) != (j - jnz)) return (i - inz) < (j - jnz) ? -1 : 1;
            int c = a.compare(inz, i - inz, b, jnz, j - jnz);
            if (c != 0) return c < 0 ? -1 : 1;
        } else {
            unsigned char ca = static_cast<unsigned char>(std::tolower(static_cast<unsigned char>(a[i])));
            unsigned char cb = static_cast<unsigned char>(std::tolower(static_cast<unsigned char>(b[j])));
            if (ca != cb) return ca < cb ? -1 : 1;
            ++i;
            ++j;
        }
    }
    if (i < a.size()) return 1;
    if (j < b.size()) return -1;
    return 0;
}

}  // namespace

bool is_hidden_gallery_segment(const std::string& seg) {
    return seg == "PRIVATE" || seg == "reviews";
}

bool is_valid_gallery_segment(const std::string& seg) {
    if (seg.empty() || seg.size() > 121) return false;
    if (is_hidden_gallery_segment(seg)) return false;
    if (!std::isalnum(static_cast<unsigned char>(seg[0]))) return false;
    for (size_t i = 1; i < seg.size(); ++i) {
        unsigned char c = static_cast<unsigned char>(seg[i]);
        if (!(std::isalnum(c) || c == '.' || c == '_' || c == '-')) return false;
    }
    return true;
}

std::optional<std::string> sanitize_gallery_path(const std::string& rel) {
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
            if (!is_valid_gallery_segment(seg)) return std::nullopt;
            parts.push_back(std::move(seg));
        }
        if (slash == std::string::npos) break;
        start = slash + 1;
    }
    std::string out;
    for (size_t i = 0; i < parts.size(); ++i) {
        if (i > 0) out.push_back('/');
        out += parts[i];
    }
    return out;
}

std::string join_gallery_path(const std::string& base, const std::string& child) {
    if (base.empty()) return child;
    if (child.empty()) return base;
    return base + "/" + child;
}

std::string parent_gallery_path(const std::string& rel) {
    const size_t slash = rel.find_last_of('/');
    return slash == std::string::npos ? "" : rel.substr(0, slash);
}

std::vector<Breadcrumb> gallery_breadcrumbs(const std::string& rel) {
    std::vector<Breadcrumb> out;
    out.push_back({"Packs", ""});
    if (rel.empty()) return out;
    std::string accum;
    size_t start = 0;
    while (start <= rel.size()) {
        size_t slash = rel.find('/', start);
        std::string seg = (slash == std::string::npos) ? rel.substr(start) : rel.substr(start, slash - start);
        if (!seg.empty()) {
            accum = join_gallery_path(accum, seg);
            out.push_back({seg, accum});
        }
        if (slash == std::string::npos) break;
        start = slash + 1;
    }
    return out;
}

namespace {

// Middle-cut an ASCII path piece. The ellipsis is inserted whole and the
// slices stay on single-byte characters so the result stays valid UTF-8.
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

std::string gallery_empty_sentence(std::size_t total_images, bool filter_active) {
    if (total_images == 0) {
        return "This pack has no images. Open another folder, or press Refresh.";
    }
    if (filter_active) {
        return "No images match this filter. Clear the filter to see the rest of the pack.";
    }
    return {};
}

std::string elide_breadcrumb_label(const std::vector<Breadcrumb>& crumbs, std::size_t max_chars) {
    std::string full;
    for (std::size_t i = 0; i < crumbs.size(); ++i) {
        if (i > 0) full += " / ";
        full += crumbs[i].label;
    }
    if (full.size() <= max_chars || crumbs.size() < 3) {
        if (full.size() <= max_chars) return full;
        return elide_ascii_middle(full, max_chars);
    }
    const std::string& head = crumbs.front().label;
    const std::string& tail = crumbs.back().label;
    const std::string sep = " / … / ";
    if (head.size() + sep.size() + tail.size() <= max_chars) return head + sep + tail;
    const std::size_t overhead = head.size() + sep.size();
    if (overhead >= max_chars) return elide_ascii_middle(full, max_chars);
    return head + sep + elide_ascii_middle(tail, max_chars - overhead);
}

std::string gallery_list_url(const std::string& rel, const std::string& worktree) {
    std::string url = "/gallery";
    bool first = true;
    auto add = [&](const char* k, const std::string& v) {
        if (v.empty()) return;
        url += (first ? "?" : "&");
        first = false;
        url += k;
        url += "=";
        url += rp::dashboard::json_util::url_encode(v);
    };
    add("dir", rel);
    add("worktree", worktree);
    return url;
}

std::string gallery_image_url(const std::string& rel, const std::string& worktree) {
    std::string url = "/gallery/image?path=" + rp::dashboard::json_util::url_encode(rel);
    if (!worktree.empty()) {
        url += "&worktree=" + rp::dashboard::json_util::url_encode(worktree);
    }
    return url;
}

GalleryDirListing parse_gallery_listing(const JsonValue& v) {
    GalleryDirListing out;
    if (const auto* f = v.find("path")) out.path = f->as_string();
    if (const auto* f = v.find("truncated")) out.truncated = f->as_bool(false);
    if (const auto* f = v.find("worktree")) out.worktree = f->as_string();
    if (const auto* dirs = v.find("dirs"); dirs && dirs->is_array()) {
        for (const auto& d : *dirs->as_array()) {
            if (d.is_string() && !is_hidden_gallery_segment(d.as_string())) {
                out.dirs.push_back(d.as_string());
            }
        }
    }
    if (const auto* imgs = v.find("images"); imgs && imgs->is_array()) {
        for (const auto& elem : *imgs->as_array()) {
            GalleryImageEntry entry;
            if (elem.is_string()) {
                entry.name = elem.as_string();
                entry.worktree = out.worktree;
            } else if (elem.is_object()) {
                if (const auto* n = elem.find("name")) entry.name = n->as_string();
                if (const auto* wt = elem.find("worktree")) entry.worktree = wt->as_string();
                if (entry.worktree.empty()) entry.worktree = out.worktree;
            }
            if (!entry.name.empty()) {
                entry.rel_path = join_gallery_path(out.path, entry.name);
                out.images.push_back(std::move(entry));
            }
        }
    }
    return out;
}

std::vector<GalleryImageEntry> filter_and_sort_gallery(const std::vector<GalleryImageEntry>& images,
                                                       const std::string& query,
                                                       bool ascending) {
    const std::string q = to_lower(trim(query));
    std::vector<GalleryImageEntry> out;
    for (const auto& img : images) {
        if (q.empty() || to_lower(img.name).find(q) != std::string::npos ||
            to_lower(img.rel_path).find(q) != std::string::npos ||
            to_lower(img.worktree).find(q) != std::string::npos) {
            out.push_back(img);
        }
    }
    std::stable_sort(out.begin(), out.end(), [&](const GalleryImageEntry& a, const GalleryImageEntry& b) {
        int c = natural_cmp(a.name, b.name);
        return ascending ? (c < 0) : (c > 0);
    });
    return out;
}

void GalleryBrowserState::apply_listing(const GalleryDirListing& listing) {
    listing_ = listing;
    open_idx_.reset();
    recompute_visible();
}

void GalleryBrowserState::set_query(const std::string& query) {
    query_ = query;
    open_idx_.reset();
    recompute_visible();
}

void GalleryBrowserState::set_ascending(bool asc) {
    ascending_ = asc;
    recompute_visible();
}

void GalleryBrowserState::recompute_visible() {
    visible_ = filter_and_sort_gallery(listing_.images, query_, ascending_);
}

void GalleryBrowserState::open_index(size_t idx) {
    if (idx < visible_.size()) open_idx_ = idx;
}

void GalleryBrowserState::close_viewer() {
    open_idx_.reset();
}

void GalleryBrowserState::next_image() {
    if (visible_.empty() || !open_idx_.has_value()) return;
    open_idx_ = (*open_idx_ + 1) % visible_.size();
}

void GalleryBrowserState::prev_image() {
    if (visible_.empty() || !open_idx_.has_value()) return;
    open_idx_ = (*open_idx_ == 0) ? (visible_.size() - 1) : (*open_idx_ - 1);
}

std::optional<GalleryImageEntry> GalleryBrowserState::current_image() const {
    if (!open_idx_.has_value() || *open_idx_ >= visible_.size()) return std::nullopt;
    return visible_[*open_idx_];
}

}  // namespace rp::dashboard::gallery
