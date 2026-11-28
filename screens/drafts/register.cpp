#include "register.hpp"

#include "drafts_screen.hpp"

namespace rp::dashboard::drafts {

std::unique_ptr<rp::dashboard::Screen> create_drafts_screen(QWidget* parent) {
  return std::make_unique<DraftsScreen>(parent);
}

rp::dashboard::ScreenFactory drafts_screen_factory() {
  return [](QWidget* parent) { return create_drafts_screen(parent); };
}

}  // namespace rp::dashboard::drafts
