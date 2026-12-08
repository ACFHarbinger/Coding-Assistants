#include "register.hpp"

#include "telemetry_screen.hpp"

namespace rp::dashboard::telemetry {

std::unique_ptr<rp::dashboard::Screen> create_telemetry_screen(QWidget* parent) {
  return std::make_unique<TelemetryScreen>(parent);
}

}  // namespace rp::dashboard::telemetry
