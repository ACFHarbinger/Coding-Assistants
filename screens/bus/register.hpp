#pragma once

// Screen registration entry point for the Agent Bus screen.

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::bus {

std::unique_ptr<rp::dashboard::Screen> create_bus_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory bus_screen_factory();

}  // namespace rp::dashboard::bus
