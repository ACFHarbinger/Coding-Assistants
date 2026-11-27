#pragma once

#include <memory>

class QWidget;

#include "dashboard/core/screen.h"

namespace rp::desk::training {

std::unique_ptr<rp::desk::Screen> create_training_screen(QWidget* parent);
rp::desk::ScreenFactory training_screen_factory();

}  // namespace rp::desk::training
