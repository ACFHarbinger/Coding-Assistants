#include "register.hpp"

#include "crawl_screen.hpp"

namespace rp::dashboard::crawl {

std::unique_ptr<rp::dashboard::Screen> create_crawl_screen(QWidget* parent) {
  return std::make_unique<CrawlScreen>(parent);
}

}  // namespace rp::dashboard::crawl
