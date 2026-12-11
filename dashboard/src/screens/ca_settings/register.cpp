#include "register.hpp"

#include "ca_settings_screen.hpp"

namespace rp::dashboard::ca_settings {

std::unique_ptr<rp::dashboard::Screen> create_ca_settings_screen(QWidget* parent) {
  return std::make_unique<CaSettingsScreen>(parent);
}

}  // namespace rp::dashboard::ca_settings
