#pragma once

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::hpo {

std::unique_ptr<rp::dashboard::Screen> create_hpo_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory hpo_screen_factory();

}  // namespace rp::dashboard::hpo
