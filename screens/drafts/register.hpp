#pragma once

#include <memory>

class QWidget;

#include "dashboard/core/screen.h"

namespace rp::dashboard::drafts {

std::unique_ptr<rp::dashboard::Screen> create_drafts_screen(QWidget* parent);
rp::dashboard::ScreenFactory drafts_screen_factory();

}  // namespace rp::dashboard::drafts
