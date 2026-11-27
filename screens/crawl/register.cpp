#include "register.hpp"

#include "crawl_screen.hpp"

namespace rp::desk::crawl {

std::unique_ptr<rp::desk::Screen> create_crawl_screen(QWidget* parent) {
  return std::make_unique<CrawlScreen>(parent);
}

rp::desk::ScreenFactory crawl_screen_factory() {
  return [](QWidget* parent) { return create_crawl_screen(parent); };
}

}  // namespace rp::desk::crawl
