#pragma once

// Screen registration entry point for the ML/Optimization Workbench Graph Builder (L3).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::workbench {

std::unique_ptr<rp::dashboard::Screen> create_workbench_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory workbench_screen_factory();

}  // namespace rp::dashboard::workbench
