#pragma once

#include <memory>

class QWidget;

#include "dashboard/core/screen.h"

namespace rp::dashboard::search {

std::unique_ptr<rp::dashboard::Screen> create_search_screen(QWidget* parent);
rp::dashboard::ScreenFactory search_screen_factory();

}  // namespace rp::dashboard::search
