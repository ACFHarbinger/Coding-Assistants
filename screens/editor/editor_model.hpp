#pragma once

// Qt-free core for the native Editor screen (#230), ported from
// dashboard/src/screens/Editor.tsx: job/set listing, set image lookup,
// crop/rotate payload building, aspect presets, and preview URLs.

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::editor {

struct Job {
  std::string id;
  std::string workflow;
  std::string asset_id;
  bool has_image = false;
};

struct ArtSet {
  std::string id;
  std::string name;
};

struct SetImage {
  std::string name;
  std::string bucket;
  int64_t width = 0;
  int64_t height = 0;
};

struct ArtSetDetail {
  std::string id;
  std::string name;
  std::vector<SetImage> images;
};

struct Crop {
  int64_t x = 0;
  int64_t y = 0;
  int64_t w = 0;
  int64_t h = 0;
};

bool parse_jobs(const json_lite::Value& root, std::vector<Job>& out);        // GET /jobs
bool parse_sets(const json_lite::Value& root, std::vector<ArtSet>& out);      // GET /sets
bool parse_set_detail(const json_lite::Value& root, ArtSetDetail& out);       // GET /sets/{id}

// Only jobs with an image are editable in the web UI.
std::vector<Job> editable_jobs(const std::vector<Job>& jobs);

// POST .../edit payload from the raw form strings. Empty w/h -> no crop;
// empty rotate -> no rotation (web UI semantics).
json_lite::Value build_edit_payload(const std::string& x, const std::string& y,
                                    const std::string& w, const std::string& h,
                                    const std::string& rotate);

// Centered crop box for an aspect preset (web UI applyAspectPreset).
Crop aspect_preset(int64_t base_w, int64_t base_h, int64_t ratio_w, int64_t ratio_h);

// Preview URLs (loopback paths the widget turns into png requests).
std::string job_image_path(const std::string& job_id);                       // /jobs/{id}/image
std::string set_image_path(const std::string& set_id, const std::string& name,
                           const std::string& bucket);                        // /sets/{id}/image?...

}  // namespace rp::dashboard::editor
