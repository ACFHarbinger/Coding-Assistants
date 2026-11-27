#pragma once

// Screen registration entry point for the Economy screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::desk::economy {

std::unique_ptr<rp::desk::Screen> create_economy_screen(QWidget* parent = nullptr);
rp::desk::ScreenFactory economy_screen_factory();

}  // namespace rp::desk::economy
