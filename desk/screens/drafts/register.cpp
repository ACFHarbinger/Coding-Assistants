#include "register.hpp"

#include "drafts_screen.hpp"

namespace rp::desk::drafts {

std::unique_ptr<rp::desk::Screen> create_drafts_screen(QWidget* parent) {
  return std::make_unique<DraftsScreen>(parent);
}

rp::desk::ScreenFactory drafts_screen_factory() {
  return [](QWidget* parent) { return create_drafts_screen(parent); };
}

}  // namespace rp::desk::drafts
