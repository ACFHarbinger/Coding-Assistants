#include "screens/atlas/shell/register.hpp"

#include "screens/atlas/shell/atlas_screen.hpp"

namespace rp::dashboard::atlas_shell {

std::unique_ptr<rp::dashboard::Screen> create_atlas_screen(QWidget* parent) {
  return std::make_unique<AtlasScreen>(parent);
}

}  // namespace rp::dashboard::atlas_shell
