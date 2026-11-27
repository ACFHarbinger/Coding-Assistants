#pragma once

#include <memory>

class QWidget;

#include "dashboard/core/screen.h"

namespace rp::desk::provenance {

std::unique_ptr<rp::desk::Screen> create_provenance_screen(QWidget* parent);
rp::desk::ScreenFactory provenance_screen_factory();

}  // namespace rp::desk::provenance
