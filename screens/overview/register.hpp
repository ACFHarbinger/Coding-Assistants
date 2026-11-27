#pragma once

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::desk::overview {

std::unique_ptr<rp::desk::Screen> create_overview_screen(QWidget* parent = nullptr);
rp::desk::ScreenFactory overview_screen_factory();

}  // namespace rp::desk::overview
