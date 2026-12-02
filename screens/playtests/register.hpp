#pragma once

// Screen registration entry point for the Playtests screen.

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::playtests {

std::unique_ptr<rp::dashboard::Screen> create_playtests_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory playtests_screen_factory();

}  // namespace rp::dashboard::playtests
