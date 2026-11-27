#pragma once

// Screen registration entry point for the Tasks screen (#222), picked up by
// Gemini 1 (#221) without requiring edits to dashboard/app/*.

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::desk::tasks {

std::unique_ptr<rp::desk::Screen> create_tasks_screen(QWidget* parent = nullptr);
rp::desk::ScreenFactory tasks_screen_factory();

}  // namespace rp::desk::tasks
