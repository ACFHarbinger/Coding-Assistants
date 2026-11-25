#include "register.hpp"

#include "provenance_screen.hpp"

namespace rp::desk::provenance {

std::unique_ptr<rp::desk::Screen> create_provenance_screen(QWidget* parent) {
  return std::make_unique<ProvenanceScreen>(parent);
}

rp::desk::ScreenFactory provenance_screen_factory() {
  return [](QWidget* parent) { return create_provenance_screen(parent); };
}

}  // namespace rp::desk::provenance
