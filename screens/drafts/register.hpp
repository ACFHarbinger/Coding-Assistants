#pragma once

#include <memory>

class QWidget;

#include "dashboard/core/screen.h"

namespace rp::desk::drafts {

std::unique_ptr<rp::desk::Screen> create_drafts_screen(QWidget* parent);
rp::desk::ScreenFactory drafts_screen_factory();

}  // namespace rp::desk::drafts
