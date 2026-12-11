#include "register.hpp"

#include "ca_orchestrate_screen.hpp"

namespace rp::dashboard::ca_orchestrate {

std::unique_ptr<rp::dashboard::Screen> create_ca_orchestrate_screen(QWidget* parent) {
  return std::make_unique<CaOrchestrateScreen>(parent);
}

}  // namespace rp::dashboard::ca_orchestrate
