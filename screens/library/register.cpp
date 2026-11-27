#include "register.hpp"

#include "library_screen.hpp"

namespace rp::desk::library {

std::unique_ptr<rp::desk::Screen> create_library_screen(QWidget* parent) {
  return std::make_unique<LibraryScreen>(parent);
}

rp::desk::ScreenFactory library_screen_factory() {
  return [](QWidget* parent) { return create_library_screen(parent); };
}

}  // namespace rp::desk::library
