#pragma once

// Screen registration entry point for the Stats screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::stats {

std::unique_ptr<rp::dashboard::Screen> create_stats_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory stats_screen_factory();

}  // namespace rp::dashboard::stats
