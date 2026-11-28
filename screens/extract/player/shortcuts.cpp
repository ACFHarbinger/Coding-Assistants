#include "shortcuts.hpp"

#include <algorithm>
#include <cmath>

namespace rp::dashboard::extract {

PlayerAction resolve_player_shortcut(const KeyInput& input) {
  if (input.modal_open || input.in_text_input || input.meta) {
    return PlayerAction::None;
  }

  // Ctrl-modified shortcuts.
  if (input.ctrl && !input.alt && !input.shift) {
    if (input.key == KeyCode::KeyW) {
      return PlayerAction::CloseActiveTab;
    }
    return PlayerAction::None;
  }
  if (input.ctrl) {
    return PlayerAction::None;
  }

  // Escape always exits fullscreen when active.
  if (input.key == KeyCode::Escape) {
    return input.is_fullscreen ? PlayerAction::ExitFullscreen : PlayerAction::None;
  }

  // Alt+Left / Alt+Right -> 10x skip.
  if (input.alt && !input.shift) {
    if (input.key == KeyCode::Left) {
      return PlayerAction::SkipBack10x;
    }
    if (input.key == KeyCode::Right) {
      return PlayerAction::SkipForward10x;
    }
    return PlayerAction::None;
  }
  if (input.alt) {
    return PlayerAction::None;
  }

  // Shift-modified shortcuts.
  if (input.shift) {
    switch (input.key) {
      case KeyCode::Left:
        return PlayerAction::FrameBack;
      case KeyCode::Right:
        return PlayerAction::FrameForward;
      case KeyCode::KeyA:
      case KeyCode::KeyL:
        return PlayerAction::ClearAbLoop;
      case KeyCode::Plus:
      case KeyCode::Equal:
        return PlayerAction::SpeedUp;
      default:
        return PlayerAction::None;
    }
  }

  // Plain unmodified shortcuts.
  switch (input.key) {
    case KeyCode::Space:
      return PlayerAction::TogglePlay;
    case KeyCode::Left:
      return PlayerAction::SkipBack;
    case KeyCode::Right:
      return PlayerAction::SkipForward;
    case KeyCode::Comma:
      return PlayerAction::FrameBack;
    case KeyCode::Period:
      return PlayerAction::FrameForward;
    case KeyCode::BracketLeft:
      return PlayerAction::SetRangeStart;
    case KeyCode::BracketRight:
      return PlayerAction::SetRangeEnd;
    case KeyCode::Home:
      return PlayerAction::GoRangeStart;
    case KeyCode::End:
      return PlayerAction::GoRangeEnd;
    case KeyCode::KeyA:
      return PlayerAction::SetAbLoopA;
    case KeyCode::KeyB:
      return PlayerAction::SetAbLoopB;
    case KeyCode::KeyL:
      return PlayerAction::ToggleAbLoop;
    case KeyCode::KeyS:
      return PlayerAction::Snapshot;
    case KeyCode::Return:
      return PlayerAction::ExtractRange;
    case KeyCode::KeyM:
      return PlayerAction::ToggleMute;
    case KeyCode::KeyF:
      return PlayerAction::ToggleFullscreen;
    case KeyCode::KeyT:
      return PlayerAction::AddTag;
    case KeyCode::KeyC:
      return PlayerAction::AddCut;
    case KeyCode::Minus:
      return PlayerAction::SpeedDown;
    case KeyCode::Plus:
    case KeyCode::Equal:
      return PlayerAction::SpeedUp;
    case KeyCode::Key0:
      return PlayerAction::SpeedReset;
    default:
      return PlayerAction::None;
  }
}

int64_t compute_wheel_seek_delta_ms(int wheel_steps, int64_t wheel_seek_ms, bool shift_held) {
  if (wheel_steps == 0) {
    return 0;
  }
  const int64_t step = std::clamp<int64_t>(wheel_seek_ms, 10, 5000);
  const int64_t mult = shift_held ? 10 : 1;
  return static_cast<int64_t>(wheel_steps) * step * mult;
}

const std::vector<double>& playback_speed_presets() {
  static const std::vector<double> kPresets = {0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0};
  return kPresets;
}

double clamp_playback_speed(double speed) {
  if (!std::isfinite(speed)) {
    return 1.0;
  }
  return std::clamp(speed, 0.25, 4.0);
}

double step_playback_speed(double current_speed, int direction) {
  const auto& presets = playback_speed_presets();
  const double cur = clamp_playback_speed(current_speed);
  if (direction > 0) {
    for (double p : presets) {
      if (p > cur + 1e-6) {
        return p;
      }
    }
    return presets.back();
  }
  if (direction < 0) {
    for (auto it = presets.rbegin(); it != presets.rend(); ++it) {
      if (*it < cur - 1e-6) {
        return *it;
      }
    }
    return presets.front();
  }
  return cur;
}

}  // namespace rp::dashboard::extract
