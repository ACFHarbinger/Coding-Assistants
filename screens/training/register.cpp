#include "register.hpp"

#include "training_screen.hpp"

namespace rp::dashboard::training {

std::unique_ptr<rp::dashboard::Screen> create_training_screen(QWidget* parent) {
  return std::make_unique<TrainingScreen>(parent);
}

rp::dashboard::ScreenFactory training_screen_factory() {
  return [](QWidget* parent) { return create_training_screen(parent); };
}

}  // namespace rp::dashboard::training
