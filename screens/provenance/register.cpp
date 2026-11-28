#include "register.hpp"

#include "provenance_screen.hpp"

namespace rp::dashboard::provenance {

std::unique_ptr<rp::dashboard::Screen> create_provenance_screen(QWidget* parent) {
  return std::make_unique<ProvenanceScreen>(parent);
}

rp::dashboard::ScreenFactory provenance_screen_factory() {
  return [](QWidget* parent) { return create_provenance_screen(parent); };
}

}  // namespace rp::dashboard::provenance
