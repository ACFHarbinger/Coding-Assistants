#pragma once

// Screen registration entry point for the Editor screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::desk::editor {

std::unique_ptr<rp::desk::Screen> create_editor_screen(QWidget* parent = nullptr);
rp::desk::ScreenFactory editor_screen_factory();

}  // namespace rp::desk::editor
