#include <cassert>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <string>

#include "screens/extract/player/player_session.hpp"
#include "screens/extract/player/shortcuts.hpp"
#include "screens/extract/player/time_format.hpp"

using namespace rp::dashboard::extract;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

void test_time_format_and_parse() {
  expect(format_time_ms(0, TimeDisplayFormat::MsMs) == "00:00:000", "0 ms MsMs");
  expect(format_time_ms(65432, TimeDisplayFormat::MsMs) == "01:05:432", "65432 ms MsMs");
  expect(format_time_ms(3661005, TimeDisplayFormat::MsMs) == "1:01:01:005", "hour MsMs");
  expect(format_time_ms(3661005, TimeDisplayFormat::Hms) == "1:01:01", "hour Hms");
  expect(format_time_ms(1250, TimeDisplayFormat::Milliseconds) == "1250 ms", "Milliseconds");
  expect(format_time_ms(1250, TimeDisplayFormat::Microseconds) == "1250000 us", "Microseconds");
  expect(format_duration_short(65400) == "01:05", "duration short");
  expect(format_duration_short(3665000) == "1:01:05", "duration short > 1h");

  // Parsing every supported format.
  expect(parse_time_ms("01:05:432") == 65432, "parse MM:SS:mmm");
  expect(parse_time_ms("01:05.432") == 65432, "parse MM:SS.mmm");
  expect(parse_time_ms("01:05") == 65000, "parse MM:SS");
  expect(parse_time_ms("1:02:03") == 3723000, "parse H:MM:SS");
  expect(parse_time_ms("1:02:03.25") == 3723250, "parse H:MM:SS.ff");
  expect(parse_time_ms("1:02:03:045") == 3723045, "parse H:MM:SS:mmm");
  expect(parse_time_ms("12.5") == 12500, "parse SS.f");
  expect(parse_time_ms("42") == 42000, "parse SS");
  expect(parse_time_ms("250ms") == 250, "parse ms suffix");
  expect(parse_time_ms("1.5s") == 1500, "parse s suffix");
  expect(parse_time_ms("2m") == 120000, "parse m suffix");
  expect(parse_time_ms("1500us") == 2, "parse us suffix");

  // Reject malformed / negative strings.
  expect(!parse_time_ms("").has_value(), "reject empty");
  expect(!parse_time_ms("-5").has_value(), "reject negative");
  expect(!parse_time_ms("01:75").has_value(), "reject secs >= 60");
  expect(!parse_time_ms("abc").has_value(), "reject garbage");

  // Skip delta & frame snapping.
  expect(skip_delta_ms(5, SkipUnit::Seconds) == 5000, "skip 5s");
  expect(skip_delta_ms(250, SkipUnit::Milliseconds) == 250, "skip 250ms");
  expect(skip_delta_ms(1.5, SkipUnit::Minutes) == 90000, "skip 1.5m");
  expect(skip_delta_ms(5000, SkipUnit::Microseconds) == 5, "skip 5000us");
  // 24 fps -> frame 10 is 416.667 ms -> rounds to 417 ms.
  expect(snap_to_frame_ms(420, 24.0) == 417, "snap 24fps");
  expect(snap_to_frame_ms(420, 0.0) == 420, "snap 0fps passthrough");
}

void test_shortcuts_and_wheel() {
  KeyInput k;
  k.key = KeyCode::Space;
  expect(resolve_player_shortcut(k) == PlayerAction::TogglePlay, "Space -> TogglePlay");

  // Typing in a text box or open modal suppresses shortcuts.
  k.in_text_input = true;
  expect(resolve_player_shortcut(k) == PlayerAction::None, "text input suppresses Space");
  k.in_text_input = false;
  k.modal_open = true;
  expect(resolve_player_shortcut(k) == PlayerAction::None, "modal suppresses Space");
  k.modal_open = false;

  k.key = KeyCode::Left;
  expect(resolve_player_shortcut(k) == PlayerAction::SkipBack, "Left -> SkipBack");
  k.shift = true;
  expect(resolve_player_shortcut(k) == PlayerAction::FrameBack, "Shift+Left -> FrameBack");
  k.key = KeyCode::Right;
  expect(resolve_player_shortcut(k) == PlayerAction::FrameForward, "Shift+Right -> FrameForward");
  k.shift = false;

  k.key = KeyCode::Comma;
  expect(resolve_player_shortcut(k) == PlayerAction::FrameBack, ", -> FrameBack");
  k.key = KeyCode::Period;
  expect(resolve_player_shortcut(k) == PlayerAction::FrameForward, ". -> FrameForward");
  k.key = KeyCode::BracketLeft;
  expect(resolve_player_shortcut(k) == PlayerAction::SetRangeStart, "[ -> SetRangeStart");
  k.key = KeyCode::BracketRight;
  expect(resolve_player_shortcut(k) == PlayerAction::SetRangeEnd, "] -> SetRangeEnd");
  k.key = KeyCode::Home;
  expect(resolve_player_shortcut(k) == PlayerAction::GoRangeStart, "Home -> GoRangeStart");
  k.key = KeyCode::End;
  expect(resolve_player_shortcut(k) == PlayerAction::GoRangeEnd, "End -> GoRangeEnd");
  k.key = KeyCode::KeyA;
  expect(resolve_player_shortcut(k) == PlayerAction::SetAbLoopA, "A -> SetAbLoopA");
  k.key = KeyCode::KeyB;
  expect(resolve_player_shortcut(k) == PlayerAction::SetAbLoopB, "B -> SetAbLoopB");
  k.key = KeyCode::KeyL;
  expect(resolve_player_shortcut(k) == PlayerAction::ToggleAbLoop, "L -> ToggleAbLoop");
  k.shift = true;
  expect(resolve_player_shortcut(k) == PlayerAction::ClearAbLoop, "Shift+L -> ClearAbLoop");
  k.shift = false;
  k.key = KeyCode::KeyS;
  expect(resolve_player_shortcut(k) == PlayerAction::Snapshot, "S -> Snapshot");
  k.key = KeyCode::Return;
  expect(resolve_player_shortcut(k) == PlayerAction::ExtractRange, "Enter -> ExtractRange");
  k.key = KeyCode::KeyM;
  expect(resolve_player_shortcut(k) == PlayerAction::ToggleMute, "M -> ToggleMute");
  k.key = KeyCode::KeyF;
  expect(resolve_player_shortcut(k) == PlayerAction::ToggleFullscreen, "F -> ToggleFullscreen");
  k.key = KeyCode::Escape;
  k.is_fullscreen = false;
  expect(resolve_player_shortcut(k) == PlayerAction::None, "Esc non-fullscreen -> None");
  k.is_fullscreen = true;
  expect(resolve_player_shortcut(k) == PlayerAction::ExitFullscreen, "Esc fullscreen -> ExitFullscreen");
  k.is_fullscreen = false;

  // Wheel seek delta & speed ladder.
  expect(compute_wheel_seek_delta_ms(1, 100, false) == 100, "wheel +100ms");
  expect(compute_wheel_seek_delta_ms(-2, 100, true) == -2000, "wheel shift -2000ms");
  expect(compute_wheel_seek_delta_ms(1, 1, false) == 10, "wheel clamp min 10ms");
  expect(compute_wheel_seek_delta_ms(1, 99999, false) == 5000, "wheel clamp max 5000ms");
  expect(std::abs(step_playback_speed(1.0, 1) - 1.25) < 1e-6, "speed up 1.0 -> 1.25");
  expect(std::abs(step_playback_speed(1.0, -1) - 0.75) < 1e-6, "speed down 1.0 -> 0.75");
  expect(std::abs(step_playback_speed(4.0, 1) - 4.0) < 1e-6, "speed ceiling 4.0");
  expect(std::abs(step_playback_speed(0.25, -1) - 0.25) < 1e-6, "speed floor 0.25");
}

void test_session_tabs_ranges_cuts_tags_ab_json() {
  PlayerSession s;
  expect(s.open_or_activate("/videos/ep01.mkv") == 0, "open ep01");
  expect(s.active()->title == "ep01.mkv", "basename ep01.mkv");

  // Refuses to close the last active video (parity row 13).
  auto close_last = s.close_tab(0);
  expect(!close_last.ok && close_last.message == "Cannot close the last active video.",
         "refuse closing last tab");
  expect(s.tab_count() == 1, "still 1 tab");

  // Set per-video state on ep01.
  s.active()->current_ms = 12345;
  s.active()->duration_ms = 120000;
  s.active()->fps = 23.976;
  s.active()->speed = 1.5;
  s.set_start_ms(10000);
  s.set_end_ms(40000);
  expect(s.has_valid_range(), "valid range 10..40s");
  expect(s.effective_range_duration_ms() == 30000, "30s effective range");

  // Overlapping cuts subtraction (parity rows 38, 40).
  expect(!s.add_cut(20000, 15000).ok, "reject cut start >= end");
  expect(s.add_cut(15000, 20000).ok, "add cut 15..20s");
  expect(s.add_cut(18000, 25000).ok, "add overlapping cut 18..25s");
  expect(s.effective_range_duration_ms() == 20000, "merged cut leaves 20s");
  auto keeps = s.keep_regions_ms();
  expect(keeps.size() == 2 && keeps[0].start_ms == 10000 && keeps[0].end_ms == 15000 &&
             keeps[1].start_ms == 25000 && keeps[1].end_ms == 40000,
         "keep regions match [10..15, 25..40]");

  // Tags stay sorted by time_ms (parity row 42).
  s.add_tag(30000, "Later");
  s.add_tag(12000, "");
  expect(s.active()->tags.size() == 2, "2 tags");
  expect(s.active()->tags[0].time_ms == 12000 && s.active()->tags[0].label == "Tag 2",
         "tags sorted ascending with default label");

  // A/B loop auto-orders if B < A.
  s.set_ab_a(20000);
  s.set_ab_b(10000);
  expect(s.active()->ab_loop.is_active(), "ab loop active");
  expect(*s.active()->ab_loop.a_ms == 10000 && *s.active()->ab_loop.b_ms == 20000,
         "ab loop auto-swapped");

  // Open second video tab; per-video configs remain isolated.
  expect(s.open_or_activate("/videos/ep02.mkv") == 1, "open ep02");
  expect(s.tab_count() == 2, "2 tabs");
  expect(!s.has_valid_range(), "ep02 starts without range");
  s.set_start_ms(2000);
  s.set_end_ms(5000);
  expect(s.add_cut_from_range().ok, "add_cut_from_range uses active range");
  expect(s.active()->cuts.size() == 1 && s.active()->cuts[0].start_ms == 2000 &&
             s.active()->cuts[0].end_ms == 5000,
         "cut from range is exact [2000, 5000]");

  // Switch back to ep01 and verify preserved state.
  expect(s.switch_to(0), "switch back to ep01");
  expect(s.active()->current_ms == 12345 && std::abs(s.active()->speed - 1.5) < 1e-6,
         "ep01 state preserved");

  // Close ep01 and reopen it -> position/range restored from session history.
  expect(s.close_tab(0).ok, "close ep01 while ep02 open");
  expect(s.tab_count() == 1 && s.active()->path == "/videos/ep02.mkv", "ep02 now active");
  s.open_or_activate("/videos/ep01.mkv");
  expect(s.active()->current_ms == 12345 && s.active()->tags.size() == 2,
         "ep01 reopened with saved position and tags");

  // JSON round-trip persistence.
  s.preferences().wheel_seek_ms = 250;
  s.preferences().time_format = TimeDisplayFormat::Hms;
  const std::string serialized = s.to_json();

  PlayerSession restored;
  expect(restored.from_json(serialized), "from_json succeeds");
  expect(restored.tab_count() == 2, "restored 2 tabs");
  expect(restored.active_index() == 1, "restored active index");
  expect(restored.preferences().wheel_seek_ms == 250, "restored wheel_seek_ms");
  expect(restored.preferences().time_format == TimeDisplayFormat::Hms, "restored time_format");
  expect(restored.active()->path == "/videos/ep01.mkv", "restored active ep01");
  expect(restored.active()->current_ms == 12345, "restored current_ms");
  expect(restored.active()->tags.size() == 2, "restored tags");
  expect(restored.active()->ab_loop.is_active(), "restored ab loop");
}

}  // namespace

int main() {
  test_time_format_and_parse();
  test_shortcuts_and_wheel();
  test_session_tabs_ranges_cuts_tags_ab_json();
  std::cout << "extract_player_core_tests: ALL PASS\n";
  return 0;
}
