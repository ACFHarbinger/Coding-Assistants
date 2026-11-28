#pragma once

// Screen registration entry point for the Crawl screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::dashboard::crawl {

std::unique_ptr<rp::dashboard::Screen> create_crawl_screen(QWidget* parent = nullptr);
rp::dashboard::ScreenFactory crawl_screen_factory();

}  // namespace rp::dashboard::crawl
