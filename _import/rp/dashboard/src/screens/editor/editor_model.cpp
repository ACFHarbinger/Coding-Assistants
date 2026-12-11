#include "editor_model.hpp"

#include <cstdio>
#include <cstdlib>

namespace rp::dashboard::editor {

bool parse_jobs(const json_lite::Value& root, std::vector<Job>& out) {
  const auto* jobs = root.find("jobs");
  if (!jobs || !jobs->is_array()) return false;
  out.clear();
  for (const auto& j : jobs->arr_val) {
    out.push_back({j.string_or("id"), j.string_or("workflow"), j.string_or("asset_id"),
                   j.bool_or("has_image")});
  }
  return true;
}

bool parse_sets(const json_lite::Value& root, std::vector<ArtSet>& out) {
  const auto* sets = root.find("sets");
  if (!sets || !sets->is_array()) return false;
  out.clear();
  for (const auto& s : sets->arr_val) {
    out.push_back({s.string_or("id"), s.string_or("name")});
  }
  return true;
}

bool parse_set_detail(const json_lite::Value& root, ArtSetDetail& out) {
  if (!root.is_object()) return false;
  out = ArtSetDetail{};
  out.id = root.string_or("id");
  out.name = root.string_or("name");
  if (const auto* images = root.find("images")) {
    if (images->is_array()) {
      for (const auto& im : images->arr_val) {
        out.images.push_back({im.string_or("name"), im.string_or("bucket"), im.int_or("width"),
                              im.int_or("height")});
      }
    }
  }
  return true;
}

std::vector<Job> editable_jobs(const std::vector<Job>& jobs) {
  std::vector<Job> out;
  for (const auto& j : jobs) {
    if (j.has_image) out.push_back(j);
  }
  return out;
}

static std::optional<int64_t> to_int(const std::string& s) {
  if (s.empty()) return std::nullopt;
  char* end = nullptr;
  const long long v = std::strtoll(s.c_str(), &end, 10);
  if (end == s.c_str()) return std::nullopt;
  return v;
}

json_lite::Value build_edit_payload(const std::string& x, const std::string& y,
                                    const std::string& w, const std::string& h,
                                    const std::string& rotate) {
  std::vector<std::pair<std::string, json_lite::Value>> fields;
  const auto wv = to_int(w);
  const auto hv = to_int(h);
  if (wv && hv && *wv > 0 && *hv > 0) {
    fields.emplace_back("x", json_lite::Value::integer(to_int(x).value_or(0)));
    fields.emplace_back("y", json_lite::Value::integer(to_int(y).value_or(0)));
    fields.emplace_back("w", json_lite::Value::integer(*wv));
    fields.emplace_back("h", json_lite::Value::integer(*hv));
  }
  if (const auto r = to_int(rotate)) {
    fields.emplace_back("rotate", json_lite::Value::integer(*r));
  }
  return json_lite::Value::object(std::move(fields));
}

Crop aspect_preset(int64_t base_w, int64_t base_h, int64_t ratio_w, int64_t ratio_h) {
  if (base_w <= 0) base_w = 1024;
  if (base_h <= 0) base_h = 1024;
  const double target = static_cast<double>(ratio_w) / static_cast<double>(ratio_h);
  const double current = static_cast<double>(base_w) / static_cast<double>(base_h);
  int64_t w = base_w;
  int64_t h = base_h;
  if (current > target) {
    w = static_cast<int64_t>(base_h * target + 0.5);
  } else {
    h = static_cast<int64_t>(base_w / target + 0.5);
  }
  Crop c;
  c.w = w;
  c.h = h;
  c.x = (base_w - w) > 0 ? (base_w - w) / 2 : 0;
  c.y = (base_h - h) > 0 ? (base_h - h) / 2 : 0;
  return c;
}

std::string job_image_path(const std::string& job_id) {
  return "/jobs/" + job_id + "/image";
}

std::string set_image_path(const std::string& set_id, const std::string& name,
                           const std::string& bucket) {
  auto enc = [](const std::string& raw) {
    std::string out;
    for (unsigned char c : raw) {
      if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
          c == '-' || c == '_' || c == '.' || c == '~') {
        out.push_back(static_cast<char>(c));
      } else {
        char buf[4];
        std::snprintf(buf, sizeof(buf), "%%%02X", c);
        out += buf;
      }
    }
    return out;
  };
  return "/sets/" + set_id + "/image?name=" + enc(name) + "&bucket=" + enc(bucket);
}

}  // namespace rp::dashboard::editor
