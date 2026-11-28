#pragma once

// Screen registration entry point for the Editor screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::editor {

std::unique_ptr<rp::dashboard::Screen> create_editor_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory editor_screen_factory();

}  // namespace rp::dashboard::editor
