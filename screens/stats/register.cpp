#include "register.hpp"

#include "stats_screen.hpp"

namespace rp::desk::stats {

std::unique_ptr<rp::desk::Screen> create_stats_screen(QWidget* parent) {
  return std::make_unique<StatsScreen>(parent);
}

rp::desk::ScreenFactory stats_screen_factory() {
  return [](QWidget* parent) { return create_stats_screen(parent); };
}

}  // namespace rp::desk::stats
