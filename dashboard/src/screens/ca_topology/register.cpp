#include "register.hpp"

#include "ca_topology_screen.hpp"

namespace rp::dashboard::ca_topology {

std::unique_ptr<rp::dashboard::Screen> create_ca_topology_screen(QWidget* parent) {
  return std::make_unique<CaTopologyScreen>(parent);
}

}  // namespace rp::dashboard::ca_topology
