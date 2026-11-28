#pragma once

// Screen registration entry point for the Report screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::report {

std::unique_ptr<rp::dashboard::Screen> create_report_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory report_screen_factory();

}  // namespace rp::dashboard::report
