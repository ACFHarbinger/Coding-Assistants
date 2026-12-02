#include "dashboard/screens/bench_review/register.hpp"

#include "dashboard/screens/bench_review/bench_review_screen.hpp"

namespace rp::dashboard::bench_review {

std::unique_ptr<rp::dashboard::Screen> create_bench_review_screen(QWidget* parent) {
  return std::make_unique<BenchReviewScreen>(parent);
}

rp::dashboard::ScreenFactory bench_review_screen_factory() {
  return [](QWidget* parent) { return create_bench_review_screen(parent); };
}

}  // namespace rp::dashboard::bench_review
