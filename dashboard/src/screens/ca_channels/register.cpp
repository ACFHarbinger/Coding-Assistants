#include "register.hpp"

#include "ca_channels_screen.hpp"

namespace rp::dashboard::ca_channels {

std::unique_ptr<rp::dashboard::Screen> create_ca_channels_screen(QWidget* parent) {
  return std::make_unique<CaChannelsScreen>(parent);
}

}  // namespace rp::dashboard::ca_channels
