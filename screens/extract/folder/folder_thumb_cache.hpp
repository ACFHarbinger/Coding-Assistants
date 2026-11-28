#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace rp::dashboard::extract {

struct FolderVideoEntry {
    std::string path;
    std::string filename;
    std::string stem;
    bool extracted{false};
    std::string thumb_cache_path;
};

// Deterministic 64-bit FNV-1a cache key for (path, file_size, mtime_ns).
std::string compute_video_thumb_cache_key(const std::string& path,
                                          int64_t size_bytes,
                                          int64_t mtime_ns);

// Resolves the on-disk JPEG thumbnail path inside `cache_dir` for `video_path`.
std::string resolve_video_thumb_path(const std::string& cache_dir,
                                     const std::string& video_path);

// Scans `folder_path` non-recursively for supported videos, natural-sorts them,
// flags `extracted` when `<out_root>/<stem>` exists and is non-empty, and
// computes each video's disk-cache JPEG thumbnail path (parity rows 3, 4, 5).
std::vector<FolderVideoEntry> scan_folder_videos(const std::string& folder_path,
                                                 const std::string& out_root,
                                                 const std::string& thumb_cache_dir);

}  // namespace rp::dashboard::extract
