#pragma once

#include <memory>

class QWidget;

#include "dashboard/core/screen.h"

namespace rp::desk::search {

std::unique_ptr<rp::desk::Screen> create_search_screen(QWidget* parent);
rp::desk::ScreenFactory search_screen_factory();

}  // namespace rp::desk::search
