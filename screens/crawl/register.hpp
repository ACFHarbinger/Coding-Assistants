#pragma once

// Screen registration entry point for the Crawl screen (#230).

#include <memory>

#include "dashboard/core/screen.h"

class QWidget;

namespace rp::desk::crawl {

std::unique_ptr<rp::desk::Screen> create_crawl_screen(QWidget* parent = nullptr);
rp::desk::ScreenFactory crawl_screen_factory();

}  // namespace rp::desk::crawl
