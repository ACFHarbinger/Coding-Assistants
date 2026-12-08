#pragma once

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::library {

std::unique_ptr<rp::dashboard::Screen> create_library_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::library
