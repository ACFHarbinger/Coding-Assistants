#include "register.hpp"

#include "search_screen.hpp"

namespace rp::dashboard::search {

std::unique_ptr<rp::dashboard::Screen> create_search_screen(QWidget* parent) {
  return std::make_unique<SearchScreen>(parent);
}

rp::dashboard::ScreenFactory search_screen_factory() {
  return [](QWidget* parent) { return create_search_screen(parent); };
}

}  // namespace rp::dashboard::search
