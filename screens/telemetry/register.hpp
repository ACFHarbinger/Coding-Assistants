#pragma once

// Screen registration entry point for the Command Telemetry screen.

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::telemetry {

std::unique_ptr<rp::dashboard::Screen> create_telemetry_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory telemetry_screen_factory();

}  // namespace rp::dashboard::telemetry
