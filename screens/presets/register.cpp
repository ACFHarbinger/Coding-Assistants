#include "register.hpp"

#include "presets_screen.hpp"

namespace rp::dashboard::presets {

std::unique_ptr<rp::dashboard::Screen> create_presets_screen(QWidget* parent) {
  return std::make_unique<PresetsScreen>(parent);
}

rp::dashboard::ScreenFactory presets_screen_factory() {
  return [](QWidget* parent) { return create_presets_screen(parent); };
}

}  // namespace rp::dashboard::presets
