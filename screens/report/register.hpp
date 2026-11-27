#pragma once

// Screen registration entry point for the Report screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::desk::report {

std::unique_ptr<rp::desk::Screen> create_report_screen(QWidget* parent = nullptr);
rp::desk::ScreenFactory report_screen_factory();

}  // namespace rp::desk::report
