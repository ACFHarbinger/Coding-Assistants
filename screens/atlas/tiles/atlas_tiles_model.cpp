#include "atlas_tiles_model.hpp"

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <locale>
#include <sstream>
#include <utility>

#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas_tiles {

using rp::dashboard::atlas::MapView;

// ---------------------------------------------------------------------------
// Pyramid
// ---------------------------------------------------------------------------

std::vector<PyramidLevel> pyramid_levels(int plate_w, int plate_h, int min_side) {
  std::vector<PyramidLevel> out;
  if (plate_w <= 0 || plate_h <= 0) return out;
  min_side = std::max(min_side, 16);
  double scale = 1.0;
  for (std::size_t i = 0;; ++i) {
    PyramidLevel lv;
    lv.index = i;
    lv.scale = scale;
    lv.width = std::max(1, static_cast<int>(std::lround(plate_w * scale)));
    lv.height = std::max(1, static_cast<int>(std::lround(plate_h * scale)));
    out.push_back(lv);
    if (std::max(lv.width, lv.height) / 2 < min_side) break;
    scale *= 0.5;
  }
  return out;
}

std::size_t choose_level(const std::vector<PyramidLevel>& levels, double zoom) {
  std::size_t best = 0;
  for (const auto& lv : levels) {
    if (lv.scale >= zoom * 0.999) best = lv.index;  // still >= 1 level px per screen px
  }
  return best;
}

LevelDraw visible_region(const PyramidLevel& level, int plate_w, int plate_h, const MapView& view,
                         double viewport_w, double viewport_h) {
  LevelDraw d;
  if (plate_w <= 0 || plate_h <= 0 || view.zoom <= 0.0) return d;
  // Plate rectangle on screen, clipped to the viewport.
  const double px0 = view.pan_x, py0 = view.pan_y;
  const double px1 = px0 + plate_w * view.zoom, py1 = py0 + plate_h * view.zoom;
  const double x0 = std::max(px0, 0.0), y0 = std::max(py0, 0.0);
  const double x1 = std::min(px1, viewport_w), y1 = std::min(py1, viewport_h);
  if (x1 <= x0 || y1 <= y0) return d;
  // Screen -> plate -> level pixels (the level may round its size, so use exact ratios).
  const double kx = static_cast<double>(level.width) / plate_w;
  const double ky = static_cast<double>(level.height) / plate_h;
  d.visible = true;
  d.dst_x = x0;
  d.dst_y = y0;
  d.dst_w = x1 - x0;
  d.dst_h = y1 - y0;
  d.src_x = (x0 - px0) / view.zoom * kx;
  d.src_y = (y0 - py0) / view.zoom * ky;
  d.src_w = d.dst_w / view.zoom * kx;
  d.src_h = d.dst_h / view.zoom * ky;
  return d;
}

// ---------------------------------------------------------------------------
// world_map.json patcher (text-preserving)
// ---------------------------------------------------------------------------

namespace {

constexpr std::size_t npos = std::string_view::npos;

struct Span {
  std::size_t b = 0;
  std::size_t e = 0;  // [b, e)
};

std::size_t skip_ws(std::string_view t, std::size_t i) {
  while (i < t.size() && (t[i] == ' ' || t[i] == '\t' || t[i] == '\r' || t[i] == '\n')) ++i;
  return i;
}

std::size_t skip_string(std::string_view t, std::size_t i) {
  if (i >= t.size() || t[i] != '"') return npos;
  for (++i; i < t.size(); ++i) {
    if (t[i] == '\\') {
      ++i;
    } else if (t[i] == '"') {
      return i + 1;
    }
  }
  return npos;
}

std::size_t skip_value(std::string_view t, std::size_t i) {
  i = skip_ws(t, i);
  if (i >= t.size()) return npos;
  if (t[i] == '"') return skip_string(t, i);
  if (t[i] == '{' || t[i] == '[') {
    int depth = 0;
    while (i < t.size()) {
      const char c = t[i];
      if (c == '"') {
        i = skip_string(t, i);
        if (i == npos) return npos;
        continue;
      }
      if (c == '{' || c == '[') ++depth;
      if (c == '}' || c == ']') {
        if (--depth == 0) return i + 1;
      }
      ++i;
    }
    return npos;
  }
  while (i < t.size() && t[i] != ',' && t[i] != '}' && t[i] != ']' && t[i] != ' ' &&
         t[i] != '\n' && t[i] != '\r' && t[i] != '\t') {
    ++i;
  }
  return i;
}

// Top-level members of the object whose '{' is at `o`.
bool object_members(std::string_view t, std::size_t o,
                    std::vector<std::pair<std::string, Span>>& out) {
  out.clear();
  if (o >= t.size() || t[o] != '{') return false;
  std::size_t i = skip_ws(t, o + 1);
  if (i < t.size() && t[i] == '}') return true;
  while (i < t.size()) {
    const std::size_t ke = skip_string(t, i);
    if (ke == npos) return false;
    std::string key(t.substr(i + 1, ke - i - 2));
    i = skip_ws(t, ke);
    if (i >= t.size() || t[i] != ':') return false;
    const std::size_t vb = skip_ws(t, i + 1);
    const std::size_t ve = skip_value(t, vb);
    if (ve == npos) return false;
    out.emplace_back(std::move(key), Span{vb, ve});
    i = skip_ws(t, ve);
    if (i < t.size() && t[i] == ',') {
      i = skip_ws(t, i + 1);
      continue;
    }
    return i < t.size() && t[i] == '}';
  }
  return false;
}

// Elements of the array whose '[' is at `a`.
bool array_elements(std::string_view t, std::size_t a, std::vector<Span>& out) {
  out.clear();
  if (a >= t.size() || t[a] != '[') return false;
  std::size_t i = skip_ws(t, a + 1);
  if (i < t.size() && t[i] == ']') return true;
  while (i < t.size()) {
    const std::size_t ve = skip_value(t, i);
    if (ve == npos) return false;
    out.push_back({i, ve});
    i = skip_ws(t, ve);
    if (i < t.size() && t[i] == ',') {
      i = skip_ws(t, i + 1);
      continue;
    }
    return i < t.size() && t[i] == ']';
  }
  return false;
}

const Span* member(const std::vector<std::pair<std::string, Span>>& members, std::string_view key) {
  for (const auto& [k, span] : members) {
    if (k == key) return &span;
  }
  return nullptr;
}

std::string unquote(std::string_view raw) {
  if (raw.size() >= 2 && raw.front() == '"' && raw.back() == '"') {
    return std::string(raw.substr(1, raw.size() - 2));
  }
  return std::string(raw);
}

std::vector<std::string> split_lines(std::string_view t) {
  std::vector<std::string> lines;
  std::size_t start = 0;
  for (std::size_t i = 0; i <= t.size(); ++i) {
    if (i == t.size() || t[i] == '\n') {
      lines.emplace_back(t.substr(start, i - start));
      start = i + 1;
    }
  }
  return lines;
}

}  // namespace

void NudgeHistory::record(NudgeStep step) {
  if (std::abs(step.before.u - step.after.u) < 1e-12 &&
      std::abs(step.before.v - step.after.v) < 1e-12) {
    return;
  }
  undo_.push_back(std::move(step));
  redo_.clear();
}

bool NudgeHistory::undo(NudgeStep& out) {
  if (undo_.empty()) return false;
  out = undo_.back();
  undo_.pop_back();
  redo_.push_back(out);
  return true;
}

bool NudgeHistory::redo(NudgeStep& out) {
  if (redo_.empty()) return false;
  out = redo_.back();
  redo_.pop_back();
  undo_.push_back(out);
  return true;
}

void NudgeHistory::clear() {
  undo_.clear();
  redo_.clear();
}

std::string format_uv(double value, int decimals) {
  value = std::clamp(value, 0.0, 1.0);
  decimals = std::clamp(decimals, 1, 9);
  std::ostringstream os;
  os.imbue(std::locale::classic());
  os << std::fixed << std::setprecision(decimals) << value;
  std::string s = os.str();
  while (s.size() > 3 && s.back() == '0' && s[s.size() - 2] != '.') s.pop_back();
  if (s.rfind("-", 0) == 0) s.erase(0, 1);  // never "-0.0"
  return s;
}

bool read_region_origins(std::string_view text, std::map<std::string, RegionOrigin>& out) {
  rp::dashboard::atlas_json::JsonValue root;
  if (!rp::dashboard::atlas_json::parse_json(text, root)) return false;
  const auto* cont = root.get("continent");
  const auto* regions = cont ? cont->get("regions") : nullptr;
  if (!regions || !regions->as_array()) return false;
  for (const auto& r : *regions->as_array()) {
    const auto* uv = r.get("world_uv");
    if (!uv || !uv->as_array() || uv->as_array()->size() != 2) continue;
    RegionOrigin o;
    o.uv = UvEdit{(*uv->as_array())[0].as_double(), (*uv->as_array())[1].as_double()};
    o.coord_confidence = r.str_or("coord_confidence");
    out[r.str_or("id")] = o;
  }
  return true;
}

WorldMapPatch patch_world_map(std::string_view text, const std::map<std::string, UvEdit>& edits,
                              bool mark_reviewed, int decimals,
                              const std::map<std::string, RegionOrigin>* origins) {
  WorldMapPatch result;
  auto fail = [&](std::string msg) {
    result.ok = false;
    result.error = std::move(msg);
    result.text.clear();
    result.changes.clear();
    result.diff.clear();
    return result;
  };

  std::vector<std::pair<std::string, Span>> root, continent, region;
  const std::size_t r0 = skip_ws(text, 0);
  if (!object_members(text, r0, root)) return fail("world_map.json is not a JSON object");
  const Span* cont = member(root, "continent");
  if (!cont || !object_members(text, cont->b, continent)) return fail("missing \"continent\" object");
  const Span* regions = member(continent, "regions");
  std::vector<Span> region_spans;
  if (!regions || !array_elements(text, regions->b, region_spans)) {
    return fail("missing \"continent.regions\" array");
  }

  struct Replacement {
    Span span;
    std::string text;
  };
  std::vector<Replacement> reps;
  std::map<std::string, bool> found;
  for (const auto& [id, _] : edits) found[id] = false;

  for (const Span& rs : region_spans) {
    if (!object_members(text, rs.b, region)) return fail("a region is not a JSON object");
    const Span* id_span = member(region, "id");
    if (!id_span) continue;
    const std::string id = unquote(text.substr(id_span->b, id_span->e - id_span->b));
    auto it = edits.find(id);
    if (it == edits.end()) continue;
    found[id] = true;

    const Span* uv = member(region, "world_uv");
    std::vector<Span> nums;
    if (!uv || !array_elements(text, uv->b, nums) || nums.size() != 2) {
      return fail("region \"" + id + "\" has no [u, v] world_uv");
    }
    RegionChange ch;
    ch.id = id;
    ch.old_u = std::string(text.substr(nums[0].b, nums[0].e - nums[0].b));
    ch.old_v = std::string(text.substr(nums[1].b, nums[1].e - nums[1].b));
    ch.new_u = format_uv(it->second.u, decimals);
    ch.new_v = format_uv(it->second.v, decimals);
    // Unchanged when the values are equal at the written precision.
    auto same = [&](const std::string& old_raw, const std::string& next) {
      rp::dashboard::atlas_json::JsonValue a;
      return rp::dashboard::atlas_json::parse_json(old_raw, a) && a.is_number() &&
             format_uv(a.as_double(), decimals) == next;
    };
    if (same(ch.old_u, ch.new_u) && same(ch.old_v, ch.new_v)) continue;

    reps.push_back({nums[0], ch.new_u});
    reps.push_back({nums[1], ch.new_v});
    if (const Span* cc = member(region, "coord_confidence")) {
      ch.old_coord_confidence = unquote(text.substr(cc->b, cc->e - cc->b));
      ch.new_coord_confidence = mark_reviewed ? "overseer_reviewed" : "drafted";
      if (origins) {
        const auto o = origins->find(id);
        if (o != origins->end() && !o->second.coord_confidence.empty() &&
            format_uv(o->second.uv.u, decimals) == ch.new_u &&
            format_uv(o->second.uv.v, decimals) == ch.new_v) {
          ch.new_coord_confidence = o->second.coord_confidence;  // back on its original spot
        }
      }
      if (ch.new_coord_confidence != ch.old_coord_confidence) {
        reps.push_back({*cc, "\"" + ch.new_coord_confidence + "\""});
      }
    }
    result.changes.push_back(std::move(ch));
  }
  for (const auto& [id, ok] : found) {
    if (!ok) return fail("unknown region id \"" + id + "\" in world_map.json");
  }

  std::sort(reps.begin(), reps.end(),
            [](const Replacement& a, const Replacement& b) { return a.span.b > b.span.b; });
  std::string out(text);
  for (const auto& r : reps) out.replace(r.span.b, r.span.e - r.span.b, r.text);

  // The result must still be valid JSON.
  rp::dashboard::atlas_json::JsonValue check;
  std::string err;
  if (!rp::dashboard::atlas_json::parse_json(out, check, &err)) {
    return fail("patched world_map.json would not parse: " + err);
  }

  // Unified-style preview (replacements never add or remove lines).
  const auto before = split_lines(text);
  const auto after = split_lines(out);
  if (!result.changes.empty()) {
    result.diff.push_back(std::string("--- a/") + kWorldMapRelPath);
    result.diff.push_back(std::string("+++ b/") + kWorldMapRelPath);
  }
  for (std::size_t i = 0; i < before.size() && i < after.size(); ++i) {
    if (before[i] == after[i]) continue;
    result.diff.push_back("@@ line " + std::to_string(i + 1) + " @@");
    result.diff.push_back("-" + before[i]);
    result.diff.push_back("+" + after[i]);
  }
  result.text = std::move(out);
  result.ok = true;
  return result;
}

}  // namespace rp::dashboard::atlas_tiles
