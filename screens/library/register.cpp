#include "register.hpp"

#include "library_screen.hpp"

namespace rp::dashboard::library {

std::unique_ptr<rp::dashboard::Screen> create_library_screen(QWidget* parent) {
  return std::make_unique<LibraryScreen>(parent);
}

}  // namespace rp::dashboard::library
