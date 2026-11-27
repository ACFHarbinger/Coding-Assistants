#include "register.hpp"

#include "presets_screen.hpp"

namespace rp::desk::presets {

std::unique_ptr<rp::desk::Screen> create_presets_screen(QWidget* parent) {
  return std::make_unique<PresetsScreen>(parent);
}

rp::desk::ScreenFactory presets_screen_factory() {
  return [](QWidget* parent) { return create_presets_screen(parent); };
}

}  // namespace rp::desk::presets
