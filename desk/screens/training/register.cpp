#include "register.hpp"

#include "training_screen.hpp"

namespace rp::desk::training {

std::unique_ptr<rp::desk::Screen> create_training_screen(QWidget* parent) {
  return std::make_unique<TrainingScreen>(parent);
}

rp::desk::ScreenFactory training_screen_factory() {
  return [](QWidget* parent) { return create_training_screen(parent); };
}

}  // namespace rp::desk::training
