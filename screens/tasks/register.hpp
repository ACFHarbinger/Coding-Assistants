#pragma once

// Screen registration entry point for the Tasks screen (#222), picked up by
// Gemini 1 (#221) without requiring edits to dashboard/app/*.

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::tasks {

std::unique_ptr<rp::dashboard::Screen> create_tasks_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory tasks_screen_factory();

}  // namespace rp::dashboard::tasks
