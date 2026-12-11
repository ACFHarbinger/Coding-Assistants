#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::ca_topology {

// Creates the Orion Topology screen ("ca-topology", lane S5).
std::unique_ptr<rp::dashboard::Screen> create_ca_topology_screen(QWidget* parent);

}  // namespace rp::dashboard::ca_topology
