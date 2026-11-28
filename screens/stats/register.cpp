#include "register.hpp"

#include "stats_screen.hpp"

namespace rp::dashboard::stats {

std::unique_ptr<rp::dashboard::Screen> create_stats_screen(QWidget* parent) {
  return std::make_unique<StatsScreen>(parent);
}

rp::dashboard::ScreenFactory stats_screen_factory() {
  return [](QWidget* parent) { return create_stats_screen(parent); };
}

}  // namespace rp::dashboard::stats
