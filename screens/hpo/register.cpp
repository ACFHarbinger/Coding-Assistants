#include "register.hpp"

#include "hpo_screen.hpp"

namespace rp::dashboard::hpo {

std::unique_ptr<rp::dashboard::Screen> create_hpo_screen(QWidget* parent) {
  return std::make_unique<HpoScreen>(parent);
}

rp::dashboard::ScreenFactory hpo_screen_factory() {
  return [](QWidget* parent) { return create_hpo_screen(parent); };
}

}  // namespace rp::dashboard::hpo
