#pragma once

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::bench_review {

std::unique_ptr<rp::dashboard::Screen> create_bench_review_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::bench_review
