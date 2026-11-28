#include "register.hpp"

#include "crawl_screen.hpp"

namespace rp::dashboard::crawl {

std::unique_ptr<rp::dashboard::Screen> create_crawl_screen(QWidget* parent) {
  return std::make_unique<CrawlScreen>(parent);
}

rp::dashboard::ScreenFactory crawl_screen_factory() {
  return [](QWidget* parent) { return create_crawl_screen(parent); };
}

}  // namespace rp::dashboard::crawl
