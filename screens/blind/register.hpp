#pragma once

// Screen registration entry point for the Blind screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::desk::blind {

std::unique_ptr<rp::desk::Screen> create_blind_screen(QWidget* parent = nullptr);
rp::desk::ScreenFactory blind_screen_factory();

}  // namespace rp::desk::blind
