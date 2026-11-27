#pragma once

#include <memory>

class QWidget;

#include "dashboard/core/screen.h"

namespace rp::desk::presets {

std::unique_ptr<rp::desk::Screen> create_presets_screen(QWidget* parent);
rp::desk::ScreenFactory presets_screen_factory();

}  // namespace rp::desk::presets
