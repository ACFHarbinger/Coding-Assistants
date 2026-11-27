#pragma once

// Screen registration entry point for the Stats screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::desk::stats {

std::unique_ptr<rp::desk::Screen> create_stats_screen(QWidget* parent = nullptr);
rp::desk::ScreenFactory stats_screen_factory();

}  // namespace rp::desk::stats
