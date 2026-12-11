#include "register.hpp"

#include "ca_memory_screen.hpp"

namespace rp::dashboard::agents {

std::unique_ptr<rp::dashboard::Screen> create_ca_memory_screen(QWidget* parent) {
  return std::make_unique<CaMemoryScreen>(parent);
}

}  // namespace rp::dashboard::agents
