#pragma once

#include <cstdint>
#include <vector>

namespace rp::dashboard::extract {

// Portable, Qt-free key codes for the Extract player shortcut resolver.
enum class KeyCode {
  Unknown,
  Space,
  Left,
  Right,
  Comma,
  Period,
  BracketLeft,
  BracketRight,
  Home,
  End,
  Escape,
  Return,
  Minus,
  Plus,
  Equal,
  Key0,
  KeyA,
  KeyB,
  KeyC,
  KeyF,
  KeyL,
  KeyM,
  KeyS,
  KeyT,
  KeyW
};

enum class PlayerAction {
  None,
  TogglePlay,
  SkipBack,
  SkipForward,
  SkipBack10x,
  SkipForward10x,
  FrameBack,
  FrameForward,
  SetRangeStart,
  SetRangeEnd,
  GoRangeStart,
  GoRangeEnd,
  SetAbLoopA,
  SetAbLoopB,
  ToggleAbLoop,
  ClearAbLoop,
  Snapshot,
  ExtractRange,
  ToggleMute,
  ToggleFullscreen,
  ExitFullscreen,
  AddTag,
  AddCut,
  SpeedDown,
  SpeedUp,
  SpeedReset,
  CloseActiveTab
};

struct KeyInput {
  KeyCode key = KeyCode::Unknown;
  bool shift = false;
  bool ctrl = false;
  bool alt = false;
  bool meta = false;
  bool in_text_input = false;
  bool modal_open = false;
  bool is_fullscreen = false;
};

// Maps a keyboard event to a player action according to the parity table
// (rows 22-25, 27-29, 34, 37, 40, 42) + A/B loop controls.
// Ignores keys when typing in a text/spin/combo input or when a modal is open
// (except Escape leaving fullscreen when not in a text input or modal).
PlayerAction resolve_player_shortcut(const KeyInput& input);

// Computes seek delta in milliseconds for mouse wheel over the video widget
// (parity row 22: +/- wheel_seek_ms, clamped 10..5000 ms; Shift multiplies 10x).
int64_t compute_wheel_seek_delta_ms(int wheel_steps, int64_t wheel_seek_ms, bool shift_held);

// Standard playback speed ladder (parity row 27: 0.25x .. 4x).
const std::vector<double>& playback_speed_presets();
double step_playback_speed(double current_speed, int direction);
double clamp_playback_speed(double speed);

}  // namespace rp::dashboard::extract
