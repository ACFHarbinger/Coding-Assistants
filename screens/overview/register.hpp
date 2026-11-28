#pragma once

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::overview {

std::unique_ptr<rp::dashboard::Screen> create_overview_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory overview_screen_factory();

}  // namespace rp::dashboard::overview
