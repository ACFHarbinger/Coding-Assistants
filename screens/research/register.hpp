#pragma once

// Screen registration entry point for the Research screen (round 11l).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::research {

std::unique_ptr<rp::dashboard::Screen> create_research_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory research_screen_factory();

}  // namespace rp::dashboard::research
