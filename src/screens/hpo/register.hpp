#pragma once

#include <memory>

#include "core/screen.h"

class QWidget;

namespace rp::dashboard::hpo {

std::unique_ptr<rp::dashboard::Screen> create_hpo_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::hpo
