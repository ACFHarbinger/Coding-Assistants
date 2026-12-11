#include "register.hpp"

#include "stats_screen.hpp"

namespace rp::dashboard::stats {

std::unique_ptr<rp::dashboard::Screen> create_stats_screen(QWidget* parent) {
  return std::make_unique<StatsScreen>(parent);
}

}  // namespace rp::dashboard::stats
