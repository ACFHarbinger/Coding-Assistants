#pragma once

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::desk::jobs {

std::unique_ptr<rp::desk::Screen> create_jobs_screen(QWidget* parent = nullptr);
rp::desk::ScreenFactory jobs_screen_factory();

}  // namespace rp::desk::jobs
