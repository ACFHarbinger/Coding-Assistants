#pragma once

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::jobs {

std::unique_ptr<rp::dashboard::Screen> create_jobs_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory jobs_screen_factory();

}  // namespace rp::dashboard::jobs
