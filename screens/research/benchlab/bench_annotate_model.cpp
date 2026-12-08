#include "bench_annotate_model.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <set>
#include <locale>
#include <sstream>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::research::bench {

namespace jl = rp::dashboard::json_lite;

const char* shape_name(Annotation::Shape s) {
  switch (s) {
    case Annotation::Shape::BBox: return "bbox";
    case Annotation::Shape::Polyline: return "polyline";
    case Annotation::Shape::Point: return "point";
  }
  return "bbox";
}

std::optional<Annotation::Shape> shape_from(std::string_view name) {
  if (name == "bbox") return Annotation::Shape::BBox;
  if (name == "polyline") return Annotation::Shape::Polyline;
  if (name == "point") return Annotation::Shape::Point;
  return std::nullopt;
}

std::vector<int> AnnotationSet::indices_for(const ImageRef& image) const {
  std::vector<int> out;
  for (int i = 0; i < static_cast<int>(items.size()); ++i) {
    if (items[static_cast<size_t>(i)].image == image) out.push_back(i);
  }
  return out;
}

double distance_to_segment(const Point& p, const Point& a, const Point& b) {
  const double dx = b.first - a.first, dy = b.second - a.second;
  const double len2 = dx * dx + dy * dy;
  double t = len2 > 0 ? ((p.first - a.first) * dx + (p.second - a.second) * dy) / len2 : 0;
  t = std::clamp(t, 0.0, 1.0);
  const double cx = a.first + t * dx - p.first, cy = a.second + t * dy - p.second;
  return std::sqrt(cx * cx + cy * cy);
}

int AnnotationSet::hit(const ImageRef& image, double x, double y, double tol) const {
  const auto idx = indices_for(image);
  for (auto it = idx.rbegin(); it != idx.rend(); ++it) {
    const Annotation& a = items[static_cast<size_t>(*it)];
    const Point p{x, y};
    if (a.shape == Annotation::Shape::BBox && a.points.size() == 2) {
      const double x0 = std::min(a.points[0].first, a.points[1].first), x1 = std::max(a.points[0].first, a.points[1].first);
      const double y0 = std::min(a.points[0].second, a.points[1].second), y1 = std::max(a.points[0].second, a.points[1].second);
      if (x >= x0 - tol && x <= x1 + tol && y >= y0 - tol && y <= y1 + tol) return *it;
    } else if (a.shape == Annotation::Shape::Point && !a.points.empty()) {
      if (std::hypot(a.points[0].first - x, a.points[0].second - y) <= tol * 1.5) return *it;
    } else if (a.shape == Annotation::Shape::Polyline) {
      for (size_t i = 1; i < a.points.size(); ++i) {
        if (distance_to_segment(p, a.points[i - 1], a.points[i]) <= tol) return *it;
      }
    }
  }
  return -1;
}

std::string AnnotationSet::next_id() const {
  std::set<std::string> used;
  for (const auto& a : items) used.insert(a.id);
  for (size_t n = items.size() + 1;; ++n) {
    std::string id = "a" + std::to_string(n);
    if (!used.count(id)) return id;
  }
}

bool parse_annotations(std::string_view json, AnnotationSet& out, std::string* error) {
  jl::Value root;
  if (!jl::parse(json, root) || !root.is_object()) {
    if (error) *error = "annotations: not a JSON object";
    return false;
  }
  out = AnnotationSet{};
  out.run = root.string_or("run");
  out.updated_at = root.string_or("updated_at");
  if (const auto* labels = root.find("labels"); labels && labels->is_array()) {
    for (const auto& l : labels->arr_val) {
      if (l.is_string()) out.labels.push_back(l.str_val);
    }
  }
  const auto* items = root.find("items");
  if (!items || !items->is_array()) {
    if (error) *error = "annotations: missing items";
    return false;
  }
  for (const auto& v : items->arr_val) {
    if (!v.is_object()) continue;
    Annotation a;
    a.id = v.string_or("id");
    const auto shape = shape_from(v.string_or("shape"));
    if (!shape) continue;
    a.shape = *shape;
    if (const auto* img = v.find("image"); img && img->is_object()) {
      const std::string kind = img->string_or("kind");
      a.image.kind = kind == "og" ? ImageRef::Kind::Og : ImageRef::Kind::Gen;
      a.image.key = kind == "og" ? img->string_or("shot") : img->string_or("file");
    }
    if (const auto* pts = v.find("points"); pts && pts->is_array()) {
      for (const auto& p : pts->arr_val) {
        if (p.is_array() && p.arr_val.size() == 2 && p.arr_val[0].is_number() && p.arr_val[1].is_number()) {
          a.points.emplace_back(p.arr_val[0].double_val, p.arr_val[1].double_val);
        }
      }
    }
    a.label = v.string_or("label");
    a.defect = v.string_or("defect");
    a.severity = static_cast<int>(v.int_or("severity", 2));
    a.note = v.string_or("note");
    a.author = v.string_or("author", "overseer");
    a.created_at = v.string_or("created_at");
    out.items.push_back(std::move(a));
  }
  return true;
}

namespace {
std::string js(std::string_view s) {
  std::ostringstream os;
  jl::write_escaped_string(os, s);
  return os.str();
}
// Locale-independent ("." decimal even when Qt applied LC_NUMERIC=pt_PT etc.).
std::string num(double v) {
  std::ostringstream os;
  os.imbue(std::locale::classic());
  os.setf(std::ios::fixed);
  os.precision(5);
  os << v;
  return os.str();
}
}  // namespace

std::string annotations_put_json(const AnnotationSet& set) {
  std::ostringstream os;
  os.imbue(std::locale::classic());
  os << "{\"labels\":[";
  for (size_t i = 0; i < set.labels.size(); ++i) os << (i ? "," : "") << js(set.labels[i]);
  os << "],\"items\":[";
  for (size_t i = 0; i < set.items.size(); ++i) {
    const Annotation& a = set.items[i];
    os << (i ? "," : "") << "{\"id\":" << js(a.id) << ",\"image\":{\"kind\":"
       << (a.image.kind == ImageRef::Kind::Og ? "\"og\",\"shot\":" : "\"gen\",\"file\":") << js(a.image.key)
       << "},\"shape\":\"" << shape_name(a.shape) << "\",\"points\":[";
    for (size_t j = 0; j < a.points.size(); ++j) {
      os << (j ? "," : "") << "[" << num(a.points[j].first) << "," << num(a.points[j].second) << "]";
    }
    os << "],\"label\":" << js(a.label) << ",\"defect\":" << js(a.defect) << ",\"severity\":" << a.severity
       << ",\"note\":" << js(a.note) << ",\"author\":" << js(a.author.empty() ? "overseer" : a.author);
    if (!a.created_at.empty()) os << ",\"created_at\":" << js(a.created_at);
    os << "}";
  }
  os << "]}";
  return os.str();
}

std::string validate_annotation(const Annotation& a) {
  if (a.label.empty() || a.label.size() > 64) return "Pick a label.";
  if (a.defect.size() > 64) return "Defect: up to 64 characters.";
  if (a.note.size() > 500) return "Note: up to 500 characters.";
  if (a.severity < 1 || a.severity > 3) return "Severity is 1, 2 or 3.";
  if (a.image.key.empty()) return "No image.";
  const size_t n = a.points.size();
  switch (a.shape) {
    case Annotation::Shape::BBox:
      if (n != 2) return "A box needs two corners.";
      if (a.points[0].first == a.points[1].first || a.points[0].second == a.points[1].second) return "The box is empty.";
      break;
    case Annotation::Shape::Polyline:
      if (n < 2 || n > 256) return "A polyline needs 2 to 256 points.";
      break;
    case Annotation::Shape::Point:
      if (n != 1) return "A point needs one position.";
      break;
  }
  for (const auto& p : a.points) {
    if (!(p.first >= 0 && p.first <= 1 && p.second >= 0 && p.second <= 1)) return "Points must be inside the image.";
  }
  return {};
}

Annotation normalised(Annotation a) {
  for (auto& p : a.points) {
    p.first = std::clamp(p.first, 0.0, 1.0);
    p.second = std::clamp(p.second, 0.0, 1.0);
  }
  if (a.shape == Annotation::Shape::BBox && a.points.size() == 2) {
    const Point lo{std::min(a.points[0].first, a.points[1].first), std::min(a.points[0].second, a.points[1].second)};
    const Point hi{std::max(a.points[0].first, a.points[1].first), std::max(a.points[0].second, a.points[1].second)};
    a.points = {lo, hi};
  }
  return a;
}

uint32_t label_colour(const std::vector<std::string>& labels, const std::string& label) {
  // Okabe-Ito-like palette, readable on dark and light images.
  static const uint32_t palette[] = {0xE69F00, 0x56B4E9, 0x009E73, 0xF0E442, 0x0072B2, 0xD55E00,
                                     0xCC79A7, 0xFFFFFF, 0x9AD0F5, 0xFF8C94, 0xB4E197, 0xC3A6FF};
  const auto it = std::find(labels.begin(), labels.end(), label);
  size_t i = it != labels.end() ? static_cast<size_t>(it - labels.begin()) : std::hash<std::string>{}(label);
  return palette[i % (sizeof palette / sizeof palette[0])];
}

}  // namespace rp::dashboard::research::bench
