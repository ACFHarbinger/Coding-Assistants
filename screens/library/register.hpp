#pragma once

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::desk::library {

std::unique_ptr<rp::desk::Screen> create_library_screen(QWidget* parent = nullptr);
rp::desk::ScreenFactory library_screen_factory();

}  // namespace rp::desk::library
