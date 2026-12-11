#include "folder_thumb_cache.hpp"

#include "screens/extract/extract_screen_session.hpp"
#include "screens/extract/gallery/gallery_model.hpp"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <filesystem>

namespace rp::dashboard::extract {

namespace {

uint64_t fnv1a_update(uint64_t h, const void* data, size_t n) {
    const auto* bytes = static_cast<const unsigned char*>(data);
    for (size_t i = 0; i < n; ++i) {
        h ^= static_cast<uint64_t>(bytes[i]);
        h *= 1099511628211ULL;
    }
    return h;
}

}  // namespace

std::string compute_video_thumb_cache_key(const std::string& path,
                                          int64_t size_bytes,
                                          int64_t mtime_ns) {
    uint64_t h = 14695981039346656037ULL;
    h = fnv1a_update(h, path.data(), path.size());
    h = fnv1a_update(h, &size_bytes, sizeof(size_bytes));
    h = fnv1a_update(h, &mtime_ns, sizeof(mtime_ns));
    char buf[17];
    std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(h));
    return std::string(buf);
}

std::string resolve_video_thumb_path(const std::string& cache_dir,
                                     const std::string& video_path) {
    if (cache_dir.empty() || video_path.empty()) return {};
    namespace fs = std::filesystem;
    std::error_code ec;
    const fs::path vp(video_path);
    int64_t sz = 0;
    int64_t mtime_ns = 0;
    if (fs::exists(vp, ec) && !ec) {
        sz = static_cast<int64_t>(fs::file_size(vp, ec));
        if (ec) sz = 0;
        ec.clear();
        const auto ft = fs::last_write_time(vp, ec);
        if (!ec) {
            mtime_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(
                           ft.time_since_epoch())
                           .count();
        }
    }
    const std::string key = compute_video_thumb_cache_key(video_path, sz, mtime_ns);
    return (fs::path(cache_dir) / (key + ".jpg")).string();
}

std::vector<FolderVideoEntry> scan_folder_videos(const std::string& folder_path,
                                                 const std::string& out_root,
                                                 const std::string& thumb_cache_dir) {
    namespace fs = std::filesystem;
    std::vector<FolderVideoEntry> out;
    std::error_code ec;
    const fs::path root_dir(folder_path);
    if (folder_path.empty() || !fs::is_directory(root_dir, ec) || ec) return out;

    std::vector<fs::path> videos;
    for (const auto& entry : fs::directory_iterator(root_dir, ec)) {
        if (ec) break;
        if (!entry.is_regular_file(ec) || ec) continue;
        const auto p = entry.path();
        if (is_supported_video_extension(p.string())) {
            videos.push_back(p);
        }
    }
    std::sort(videos.begin(), videos.end(), [](const fs::path& a, const fs::path& b) {
        return natural_compare(a.filename().string(), b.filename().string()) < 0;
    });

    out.reserve(videos.size());
    for (const auto& vp : videos) {
        FolderVideoEntry item;
        item.path = vp.string();
        item.filename = vp.filename().string();
        item.stem = vp.stem().string();
        if (!out_root.empty()) {
            const fs::path sub = fs::path(out_root) / item.stem;
            std::error_code sub_ec;
            if (fs::is_directory(sub, sub_ec) && !sub_ec) {
                auto it = fs::directory_iterator(sub, sub_ec);
                if (!sub_ec && it != fs::directory_iterator()) item.extracted = true;
            }
        }
        if (!thumb_cache_dir.empty()) {
            item.thumb_cache_path = resolve_video_thumb_path(thumb_cache_dir, item.path);
        }
        out.push_back(std::move(item));
    }
    return out;
}

}  // namespace rp::dashboard::extract
