#pragma once

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::atlas_shell {

// Factory for MainWindow::register_default_screens() (lazy screen instantiation).
std::unique_ptr<rp::dashboard::Screen> create_atlas_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::atlas_shell
