#pragma once

#include <memory>

class QWidget;

#include "dashboard/core/screen.h"

namespace rp::dashboard::training {

std::unique_ptr<rp::dashboard::Screen> create_training_screen(QWidget* parent);
rp::dashboard::ScreenFactory training_screen_factory();

}  // namespace rp::dashboard::training
