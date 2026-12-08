#pragma once

// Screen registration entry point for the Cast screen.

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::cast {

std::unique_ptr<rp::dashboard::Screen> create_cast_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::cast
