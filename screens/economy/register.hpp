#pragma once

// Screen registration entry point for the Economy screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::economy {

std::unique_ptr<rp::dashboard::Screen> create_economy_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::economy
