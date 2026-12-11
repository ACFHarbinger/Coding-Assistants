#pragma once

#include <memory>

#include "core/screen.h"

class QWidget;

namespace rp::dashboard::overview {

std::unique_ptr<rp::dashboard::Screen> create_overview_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::overview
