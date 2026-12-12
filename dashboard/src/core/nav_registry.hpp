#pragma once

#include <string>
#include <string_view>
#include <vector>

#include "core/screen.h"

namespace rp::dashboard {

// Canonical navigation groups matching the dashboard shell.
std::vector<std::string> default_nav_groups();

// Default screen descriptors (used by MainWindow for left navigation).
std::vector<ScreenDescriptor> default_screen_descriptors();

// Resolves aliases ("" and "home" -> "overview", gallery/media -> review, queue -> jobs,
// agents -> "ca-home").
std::string resolve_screen_alias(std::string_view screen_id);

// Case-insensitive substring filter over label, group, summary, and id.
std::vector<ScreenDescriptor> filter_screens(const std::vector<ScreenDescriptor>& items,
                                             std::string_view query);

}  // namespace rp::dashboard
