#include "register.hpp"

#include "hpo_screen.hpp"

namespace rp::dashboard::hpo {

std::unique_ptr<rp::dashboard::Screen> create_hpo_screen(QWidget* parent) {
  return std::make_unique<HpoScreen>(parent);
}

}  // namespace rp::dashboard::hpo
