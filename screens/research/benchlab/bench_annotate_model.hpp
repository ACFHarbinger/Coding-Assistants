#pragma once

// Bench Lab step 2, Qt-free: defect annotations (bbox / polyline / point + label, defect,
// severity, note) for one run, matching the control sidecar ``rp-bench-annotations@1``
// (control/src/dashboard/bench_annotations.py). Coordinates are normalised 0..1 in image
// space, so they do not depend on the zoom or the widget size.

#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace rp::dashboard::research::bench {

struct ImageRef {
  enum class Kind { Gen, Og };
  Kind kind = Kind::Gen;
  std::string key;  // png file (gen) or shot (og)
  bool operator==(const ImageRef& o) const { return kind == o.kind && key == o.key; }
  std::string label() const { return kind == Kind::Og ? "OG " + key : key; }
};

using Point = std::pair<double, double>;

struct Annotation {
  enum class Shape { BBox, Polyline, Point };
  std::string id;
  ImageRef image;
  Shape shape = Shape::BBox;
  std::vector<Point> points;
  std::string label;
  std::string defect;
  int severity = 2;  // 1 minor, 2 clear, 3 severe
  std::string note;
  std::string author = "overseer";
  std::string created_at;
};

const char* shape_name(Annotation::Shape s);
std::optional<Annotation::Shape> shape_from(std::string_view name);

struct AnnotationSet {
  std::string run;
  std::string updated_at;
  std::vector<std::string> labels;
  std::vector<Annotation> items;

  std::vector<int> indices_for(const ImageRef& image) const;
  int count_for(const ImageRef& image) const { return static_cast<int>(indices_for(image).size()); }
  // Index of the topmost (last drawn) annotation on `image` under (x, y), or -1.
  // `tol` is the pick distance in normalised units for points and polylines.
  int hit(const ImageRef& image, double x, double y, double tol = 0.015) const;
  std::string next_id() const;  // unique "a<n>" id within this set
};

bool parse_annotations(std::string_view json, AnnotationSet& out, std::string* error = nullptr);
std::string annotations_put_json(const AnnotationSet& set);  // body for PUT .../annotations

// Empty when `a` would pass the server's checks; else the reason.
std::string validate_annotation(const Annotation& a);

// Bbox corners ordered (min, max) and clamped to 0..1; other shapes clamped only.
Annotation normalised(Annotation a);

double distance_to_segment(const Point& p, const Point& a, const Point& b);

// Stable colour per label (index into the vocabulary): 0xRRGGBB.
uint32_t label_colour(const std::vector<std::string>& labels, const std::string& label);

}  // namespace rp::dashboard::research::bench
