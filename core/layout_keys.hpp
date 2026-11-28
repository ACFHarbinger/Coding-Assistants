#pragma once

// Qt-free key naming and safe-route sanitization for persistent dashboard
// layout, last screen, splitters, and per-screen filter/sort state (#258).
// Kept free of Qt headers so dashboard_core_tests verifies key naming and
// route safety in both full-Qt and core-only builds.

#include <optional>
#include <string>
#include <string_view>

#include "dashboard/core/screen.h"

namespace rp::dashboard {

// Sanitizes a single QSettings path segment into a canonical lowercase token
// containing only [a-z0-9_-]. Empty or all-invalid input falls back to "default".
std::string sanitize_layout_segment(std::string_view raw);

// Canonical QSettings keys for all persisted layout state.
std::string layout_root_group();
std::string window_geometry_key();
std::string window_state_key();
std::string last_route_key();
std::string nav_filter_key();

std::string splitter_key(std::string_view screen_id, std::string_view splitter_name = "main");
std::string screen_filter_key(std::string_view screen_id, std::string_view filter_name);
std::string screen_sort_key(std::string_view screen_id, std::string_view sort_name = "order");
std::string screen_pref_key(std::string_view screen_id, std::string_view pref_name);

// Returns true when a route query parameter is safe to persist across restarts:
// allowlisted key, non-sensitive, no control characters, no ".." traversal,
// bounded length, and no raw absolute local filesystem paths.
bool is_safe_route_param(std::string_view key, std::string_view value);

// Returns a sanitized NavigationRequest safe for persistence across restarts,
// or std::nullopt if screen_id is empty or invalid.
std::optional<NavigationRequest> sanitize_persisted_route(const NavigationRequest& req);

// Serializes / deserializes a sanitized route for QSettings storage.
std::string format_persisted_route(const NavigationRequest& req);
std::optional<NavigationRequest> parse_persisted_route(std::string_view raw);

}  // namespace rp::dashboard
