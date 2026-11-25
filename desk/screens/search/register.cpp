#include "register.hpp"

#include "search_screen.hpp"

namespace rp::desk::search {

std::unique_ptr<rp::desk::Screen> create_search_screen(QWidget* parent) {
  return std::make_unique<SearchScreen>(parent);
}

rp::desk::ScreenFactory search_screen_factory() {
  return [](QWidget* parent) { return create_search_screen(parent); };
}

}  // namespace rp::desk::search
