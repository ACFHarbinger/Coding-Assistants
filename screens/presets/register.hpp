#pragma once

#include <memory>

class QWidget;

#include "dashboard/core/screen.h"

namespace rp::dashboard::presets {

std::unique_ptr<rp::dashboard::Screen> create_presets_screen(QWidget* parent);
rp::dashboard::ScreenFactory presets_screen_factory();

}  // namespace rp::dashboard::presets
