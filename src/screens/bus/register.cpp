#include "register.hpp"

#include "bus_screen.hpp"

namespace rp::dashboard::bus {

std::unique_ptr<rp::dashboard::Screen> create_bus_screen(QWidget* parent) {
  return std::make_unique<BusScreen>(parent);
}

}  // namespace rp::dashboard::bus
