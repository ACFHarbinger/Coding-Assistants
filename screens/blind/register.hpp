#pragma once

// Screen registration entry point for the Blind screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::blind {

std::unique_ptr<rp::dashboard::Screen> create_blind_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory blind_screen_factory();

}  // namespace rp::dashboard::blind
