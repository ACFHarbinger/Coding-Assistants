#pragma once

// Screen registration entry point for the Stats screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::stats {

std::unique_ptr<rp::dashboard::Screen> create_stats_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::stats
