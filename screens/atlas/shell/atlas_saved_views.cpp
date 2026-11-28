#include "dashboard/screens/atlas/shell/atlas_saved_views.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <iomanip>
#include <locale>
#include <set>
#include <sstream>

#include "dashboard/core/url_policy.hpp"
#include "dashboard/screens/atlas/common/atlas_json.hpp"

namespace rp::dashboard::atlas_shell {

namespace {

std::string trim_ascii(std::string_view sv) {
  std::size_t a = 0;
  while (a < sv.size() && std::isspace(static_cast<unsigned char>(sv[a]))) ++a;
  std::size_t b = sv.size();
  while (b > a && std::isspace(static_cast<unsigned char>(sv[b - 1]))) --b;
  return std::string(sv.substr(a, b - a));
}

std::string to_lower_ascii(std::string_view sv) {
  std::string out;
  out.reserve(sv.size());
  for (unsigned char c : sv) {
    out.push_back(static_cast<char>(std::tolower(c)));
  }
  return out;
}

bool has_control_char(std::string_view sv) {
  for (unsigned char c : sv) {
    if (c < 0x20 || c == 0x7f) return true;
  }
  return false;
}

bool has_parent_traversal(std::string_view sv) {
  if (sv.find("..") == std::string_view::npos) return false;
  std::size_t pos = 0;
  while (pos <= sv.size()) {
    std::size_t sep = sv.find_first_of("/\\", pos);
    if (sep == std::string_view::npos) sep = sv.size();
    if (sv.substr(pos, sep - pos) == "..") return true;
    if (sep == sv.size()) break;
    pos = sep + 1;
  }
  return false;
}

void write_json_string(std::ostringstream& oss, std::string_view s) {
  oss << '"';
  for (unsigned char c : s) {
    switch (c) {
      case '"': oss << "\\\""; break;
      case '\\': oss << "\\\\"; break;
      case '\b': oss << "\\b"; break;
      case '\f': oss << "\\f"; break;
      case '\n': oss << "\\n"; break;
      case '\r': oss << "\\r"; break;
      case '\t': oss << "\\t"; break;
      default:
        if (c < 0x20) {
          oss << "\\u00" << std::hex << std::setw(2) << std::setfill('0')
              << static_cast<int>(c) << std::dec;
        } else {
          oss << static_cast<char>(c);
        }
        break;
    }
  }
  oss << '"';
}

void write_json_double(std::ostringstream& oss, double v) {
  if (!std::isfinite(v)) v = 0.0;
  oss << std::setprecision(8) << v;
}

bool bool_or(const rp::dashboard::atlas_json::JsonValue& obj, const char* key, bool fallback) {
  if (const auto* v = obj.get(key); v && v->is_bool()) {
    return std::get<bool>(v->data);
  }
  return fallback;
}

double num_or(const rp::dashboard::atlas_json::JsonValue& obj, const char* key, double fallback) {
  if (const auto* v = obj.get(key); v && v->is_number()) {
    const double d = std::get<double>(v->data);
    if (std::isfinite(d)) return d;
  }
  return fallback;
}

SavedAtlasView sanitize_view(SavedAtlasView v) {
  v.zoom = std::clamp(std::isfinite(v.zoom) ? v.zoom : 1.0, 0.25, 8.0);
  v.pan_x = std::isfinite(v.pan_x) ? v.pan_x : 0.0;
  v.pan_y = std::isfinite(v.pan_y) ? v.pan_y : 0.0;
  v.center_u = std::clamp(std::isfinite(v.center_u) ? v.center_u : 0.5, 0.0, 1.0);
  v.center_v = std::clamp(std::isfinite(v.center_v) ? v.center_v : 0.5, 0.0, 1.0);
  v.region_art_opacity =
      std::clamp(std::isfinite(v.region_art_opacity) ? v.region_art_opacity : 0.80, 0.0, 1.0);
  v.selected_pin_id = trim_ascii(v.selected_pin_id);
  v.selected_building_region_id = trim_ascii(v.selected_building_region_id);
  v.selected_building_id = trim_ascii(v.selected_building_id);
  v.selected_who_id = trim_ascii(v.selected_who_id);
  if (v.selected_building_id.empty()) {
    v.selected_building_region_id.clear();
  }
  return v;
}

}  // namespace

bool validate_saved_view_name(std::string_view raw, std::string& cleaned_out,
                              std::string* error_out) {
  const std::string cleaned = trim_ascii(raw);
  if (cleaned.empty()) {
    if (error_out) *error_out = "View name cannot be empty.";
    return false;
  }
  if (cleaned.size() > kMaxSavedViewNameLength) {
    if (error_out) *error_out = "View name must be 64 characters or fewer.";
    return false;
  }
  if (has_control_char(cleaned)) {
    if (error_out) *error_out = "View name cannot contain control characters.";
    return false;
  }
  if (has_parent_traversal(cleaned)) {
    if (error_out) *error_out = "View name cannot contain '..' path segments.";
    return false;
  }
  const std::string low = to_lower_ascii(cleaned);
  if (low == "map" || low == "graph") {
    if (error_out) *error_out = "Names 'map' and 'graph' are reserved for view modes.";
    return false;
  }
  cleaned_out = cleaned;
  return true;
}

const SavedAtlasView* find_saved_view(const std::vector<SavedAtlasView>& views,
                                      std::string_view name) {
  const std::string key = to_lower_ascii(trim_ascii(name));
  if (key.empty()) return nullptr;
  for (const auto& v : views) {
    if (to_lower_ascii(trim_ascii(v.name)) == key) return &v;
  }
  return nullptr;
}

SavedAtlasView* find_saved_view_mut(std::vector<SavedAtlasView>& views, std::string_view name) {
  const std::string key = to_lower_ascii(trim_ascii(name));
  if (key.empty()) return nullptr;
  for (auto& v : views) {
    if (to_lower_ascii(trim_ascii(v.name)) == key) return &v;
  }
  return nullptr;
}

bool upsert_saved_view(std::vector<SavedAtlasView>& views, SavedAtlasView view,
                       std::string* error_out) {
  std::string cleaned;
  if (!validate_saved_view_name(view.name, cleaned, error_out)) return false;
  view.name = cleaned;
  view = sanitize_view(std::move(view));

  if (SavedAtlasView* existing = find_saved_view_mut(views, cleaned)) {
    *existing = std::move(view);
    return true;
  }
  views.push_back(std::move(view));
  return true;
}

bool rename_saved_view_in_list(std::vector<SavedAtlasView>& views, std::string_view old_name,
                               std::string_view new_name, std::string* error_out) {
  std::string cleaned_new;
  if (!validate_saved_view_name(new_name, cleaned_new, error_out)) return false;

  SavedAtlasView* target = find_saved_view_mut(views, old_name);
  if (!target) {
    if (error_out) *error_out = "Saved view not found.";
    return false;
  }

  const std::string old_key = to_lower_ascii(trim_ascii(target->name));
  const std::string new_key = to_lower_ascii(cleaned_new);
  if (old_key != new_key && find_saved_view(views, cleaned_new) != nullptr) {
    if (error_out) *error_out = "A saved view named '" + cleaned_new + "' already exists.";
    return false;
  }

  target->name = cleaned_new;
  return true;
}

bool delete_saved_view_from_list(std::vector<SavedAtlasView>& views, std::string_view name) {
  const std::string key = to_lower_ascii(trim_ascii(name));
  if (key.empty()) return false;
  const auto it = std::remove_if(views.begin(), views.end(), [&](const SavedAtlasView& v) {
    return to_lower_ascii(trim_ascii(v.name)) == key;
  });
  if (it == views.end()) return false;
  views.erase(it, views.end());
  return true;
}

std::string serialize_saved_views_json(const std::vector<SavedAtlasView>& views) {
  std::ostringstream oss;
  oss.imbue(std::locale::classic());
  oss << "{\"version\":" << kSavedAtlasViewsSchemaVersion << ",\"views\":[";
  for (std::size_t i = 0; i < views.size(); ++i) {
    if (i > 0) oss << ',';
    const SavedAtlasView v = sanitize_view(views[i]);
    oss << '{';
    oss << "\"name\":";
    write_json_string(oss, v.name);
    oss << ",\"mode\":";
    write_json_string(oss, v.mode == AtlasViewMode::Graph ? "graph" : "map");
    oss << ",\"zoom\":";
    write_json_double(oss, v.zoom);
    oss << ",\"pan_x\":";
    write_json_double(oss, v.pan_x);
    oss << ",\"pan_y\":";
    write_json_double(oss, v.pan_y);
    oss << ",\"has_center_uv\":" << (v.has_center_uv ? "true" : "false");
    oss << ",\"center_u\":";
    write_json_double(oss, v.center_u);
    oss << ",\"center_v\":";
    write_json_double(oss, v.center_v);
    oss << ",\"region_art_enabled\":" << (v.region_art_enabled ? "true" : "false");
    oss << ",\"region_art_opacity\":";
    write_json_double(oss, v.region_art_opacity);
    oss << ",\"buildings_enabled\":" << (v.buildings_enabled ? "true" : "false");
    oss << ",\"pin_portraits_enabled\":" << (v.pin_portraits_enabled ? "true" : "false");
    oss << ",\"pin_medallions_enabled\":" << (v.pin_medallions_enabled ? "true" : "false");
    oss << ",\"undecided_only\":" << (v.undecided_only ? "true" : "false");
    oss << ",\"show_mechanics\":" << (v.show_mechanics ? "true" : "false");
    oss << ",\"safe_share\":" << (v.safe_share ? "true" : "false");
    oss << ",\"selected_pin_id\":";
    write_json_string(oss, v.selected_pin_id);
    oss << ",\"selected_building_region_id\":";
    write_json_string(oss, v.selected_building_region_id);
    oss << ",\"selected_building_id\":";
    write_json_string(oss, v.selected_building_id);
    oss << ",\"selected_who_id\":";
    write_json_string(oss, v.selected_who_id);
    oss << '}';
  }
  oss << "]}";
  return oss.str();
}

bool deserialize_saved_views_json(std::string_view json_text, std::vector<SavedAtlasView>& out,
                                  std::string* error_out) {
  out.clear();
  if (trim_ascii(json_text).empty()) return true;

  rp::dashboard::atlas_json::JsonValue root;
  rp::dashboard::atlas_json::JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "Saved views root must be a JSON object.";
    return false;
  }
  const auto* arr = root.get("views");
  if (!arr || !arr->is_array()) {
    if (error_out) *error_out = "Saved views JSON missing 'views' array.";
    return false;
  }

  std::set<std::string> seen;
  for (const auto& entry : *arr->as_array()) {
    if (!entry.is_object()) continue;
    std::string cleaned_name;
    if (!validate_saved_view_name(entry.str_or("name"), cleaned_name)) continue;
    const std::string key = to_lower_ascii(cleaned_name);
    if (!seen.insert(key).second) continue;

    SavedAtlasView v;
    v.name = cleaned_name;
    v.mode = (to_lower_ascii(entry.str_or("mode", "map")) == "graph") ? AtlasViewMode::Graph
                                                                      : AtlasViewMode::Map;
    v.zoom = num_or(entry, "zoom", 1.0);
    v.pan_x = num_or(entry, "pan_x", 0.0);
    v.pan_y = num_or(entry, "pan_y", 0.0);
    v.has_center_uv = bool_or(entry, "has_center_uv", false);
    v.center_u = num_or(entry, "center_u", 0.5);
    v.center_v = num_or(entry, "center_v", 0.5);
    v.region_art_enabled = bool_or(entry, "region_art_enabled", true);
    v.region_art_opacity = num_or(entry, "region_art_opacity", 0.80);
    v.buildings_enabled = bool_or(entry, "buildings_enabled", true);
    v.pin_portraits_enabled = bool_or(entry, "pin_portraits_enabled", true);
    v.pin_medallions_enabled = bool_or(entry, "pin_medallions_enabled", true);
    v.undecided_only = bool_or(entry, "undecided_only", false);
    v.show_mechanics = bool_or(entry, "show_mechanics", false);
    v.safe_share = bool_or(entry, "safe_share", false);
    v.selected_pin_id = entry.str_or("selected_pin_id");
    v.selected_building_region_id = entry.str_or("selected_building_region_id");
    v.selected_building_id = entry.str_or("selected_building_id");
    v.selected_who_id = entry.str_or("selected_who_id");
    out.push_back(sanitize_view(std::move(v)));
  }
  return true;
}

std::string format_atlas_saved_view_uri(std::string_view view_name) {
  std::string cleaned;
  if (!validate_saved_view_name(view_name, cleaned)) return {};
  rp::dashboard::NavigationRequest req;
  req.screen_id = "atlas";
  req.params["view"] = cleaned;
  return rp::dashboard::format_navigation_uri(req);
}

std::optional<std::string> parse_atlas_saved_view_uri(std::string_view uri) {
  const rp::dashboard::NavigationRequest req = rp::dashboard::parse_navigation_uri(uri);
  if (req.screen_id != "atlas") return std::nullopt;
  const AtlasRoute route = parse_atlas_route(req);
  if (route.saved_view_name.empty()) return std::nullopt;
  std::string cleaned;
  if (!validate_saved_view_name(route.saved_view_name, cleaned)) return std::nullopt;
  return cleaned;
}

std::string format_saved_view_summary(const SavedAtlasView& view) {
  std::ostringstream oss;
  oss.imbue(std::locale::classic());
  oss << (view.mode == AtlasViewMode::Graph ? "2D Graph" : "Map");
  if (view.mode == AtlasViewMode::Map) {
    oss << " · " << static_cast<int>(std::llround(view.zoom * 100.0)) << "%";
  }
  if (view.safe_share) oss << " · Safe T0";
  if (view.undecided_only) oss << " · Undecided";
  if (view.show_mechanics) oss << " · GDD";
  if (!view.selected_building_id.empty()) {
    oss << " · " << view.selected_building_region_id << "/" << view.selected_building_id;
  } else if (!view.selected_pin_id.empty()) {
    oss << " · " << view.selected_pin_id;
  } else if (!view.selected_who_id.empty()) {
    oss << " · " << view.selected_who_id;
  }
  return oss.str();
}

}  // namespace rp::dashboard::atlas_shell
