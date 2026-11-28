#include "register.hpp"

#include "library_screen.hpp"

namespace rp::dashboard::library {

std::unique_ptr<rp::dashboard::Screen> create_library_screen(QWidget* parent) {
  return std::make_unique<LibraryScreen>(parent);
}

rp::dashboard::ScreenFactory library_screen_factory() {
  return [](QWidget* parent) { return create_library_screen(parent); };
}

}  // namespace rp::dashboard::library
