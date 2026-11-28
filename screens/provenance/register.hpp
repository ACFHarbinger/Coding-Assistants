#pragma once

#include <memory>

class QWidget;

#include "dashboard/core/screen.h"

namespace rp::dashboard::provenance {

std::unique_ptr<rp::dashboard::Screen> create_provenance_screen(QWidget* parent);
rp::dashboard::ScreenFactory provenance_screen_factory();

}  // namespace rp::dashboard::provenance
