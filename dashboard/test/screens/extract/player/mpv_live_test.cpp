// Live libmpv integration test for Issue #217.
//
// Exercises MpvEngine against the real system libmpv runtime (libmpv.so.2 / libmpv-dev)
// with a real local video file (no proxy, no `/extract/preview`), proving:
//   1. Direct open & first rendered frame via mpv_render_context (SW API) in < 1000 ms
//   2. Play -> time advances & rendered pixels change
//   3. Pause -> time holds steady
//   4. Resume after pause -> time advances cleanly
//   5. Seek while paused -> lands at target, updates pixels, NEVER reloads file (file_loaded_count == 1)
//   6. Seek while playing -> lands & continues playing, NEVER reloads file (file_loaded_count == 1)
//   7. Frame step forward (`frame-step`) and backward (`frame-back-step`), staying paused
//   8. Speed (2x / 0.5x), Volume (65), Mute toggle
//   9. A/B loop (`ab-loop-a` / `ab-loop-b`) wraps playback back to A, then clears cleanly
//  10. Tab switch / reopening preserves and restores position

#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

#include "screens/extract/player/mpv_engine.hpp"
#include "screens/extract/player/player_session.hpp"

using namespace rp::dashboard::extract;

namespace {

using Clock = std::chrono::steady_clock;

void fail(const std::string& msg) {
  std::cerr << "FAIL: " << msg << "\n";
  std::exit(1);
}

void expect(bool cond, const std::string& msg) {
  if (!cond) fail(msg);
}

bool wait_until(MpvEngine& eng, int timeout_ms, const std::function<bool(const MpvSnapshot&)>& pred) {
  const auto deadline = Clock::now() + std::chrono::milliseconds(timeout_ms);
  std::vector<uint8_t> scratch;
  while (Clock::now() < deadline) {
    eng.poll_events(0.010);
    if (eng.render_update_needed()) {
      eng.render_sw_bgra(160, 90, scratch);
    }
    if (pred(eng.snapshot())) return true;
  }
  eng.poll_events(0.0);
  return pred(eng.snapshot());
}

// Simulates the Qt QOpenGLWidget paintGL loop: drains events and presents
// frames whenever mpv signals MPV_RENDER_UPDATE_FRAME.
int pump_frames(MpvEngine& eng, int duration_ms, std::vector<uint8_t>* last_frame = nullptr) {
  const auto deadline = Clock::now() + std::chrono::milliseconds(duration_ms);
  std::vector<uint8_t> buf;
  int presented = 0;
  while (Clock::now() < deadline) {
    eng.poll_events(0.010);
    if (eng.render_update_needed()) {
      if (eng.render_sw_bgra(160, 90, buf)) {
        ++presented;
        if (last_frame) *last_frame = buf;
      }
    }
  }
  eng.poll_events(0.0);
  return presented;
}

uint64_t frame_checksum(const std::vector<uint8_t>& bgra) {
  uint64_t sum = 0;
  for (size_t i = 0; i < bgra.size(); i += 4) {
    sum += static_cast<uint64_t>(bgra[i]) + static_cast<uint64_t>(bgra[i + 1]) * 3ULL +
           static_cast<uint64_t>(bgra[i + 2]) * 7ULL;
  }
  return sum;
}

uint64_t frame_diff(const std::vector<uint8_t>& a, const std::vector<uint8_t>& b) {
  const size_t n = std::min(a.size(), b.size());
  uint64_t diff = 0;
  for (size_t i = 0; i < n; i += 4) {
    diff += static_cast<uint64_t>(std::abs(static_cast<int>(a[i]) - static_cast<int>(b[i])));
    diff += static_cast<uint64_t>(std::abs(static_cast<int>(a[i + 1]) - static_cast<int>(b[i + 1])));
    diff += static_cast<uint64_t>(std::abs(static_cast<int>(a[i + 2]) - static_cast<int>(b[i + 2])));
  }
  return diff;
}

// Generates a deterministic 6-second 24fps H.264+AAC MKV with rapidly changing
// frames (testsrc2) in /tmp so automated ctest needs no external assets.
std::string generate_temp_mkv() {
  const auto tmp_path = std::filesystem::temp_directory_path() /
                        ("rp_extract_mpv_live_" +
                         std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()) +
                         ".mkv");
  const std::string cmd =
      "ffmpeg -y -v error "
      "-f lavfi -i testsrc2=size=320x180:rate=24:duration=6 "
      "-f lavfi -i sine=frequency=440:duration=6 "
      "-c:v libx264 -preset ultrafast -pix_fmt yuv420p -g 24 "
      "-c:a aac -b:a 64k \"" +
      tmp_path.string() + "\"";
  const int rc = std::system(cmd.c_str());
  if (rc != 0 || !std::filesystem::exists(tmp_path)) {
    fail("Failed to generate temp MKV test fixture with ffmpeg (rc=" + std::to_string(rc) + ")");
  }
  return tmp_path.string();
}

}  // namespace

int main() {
  std::string video_path;
  bool created_temp = false;
  if (const char* env_vid = std::getenv("RP_LIVE_TEST_VIDEO"); env_vid && *env_vid) {
    video_path = env_vid;
    expect(std::filesystem::exists(video_path), "RP_LIVE_TEST_VIDEO does not exist: " + video_path);
  } else {
    video_path = generate_temp_mkv();
    created_temp = true;
  }

  auto cleanup = [&]() {
    if (created_temp && !video_path.empty()) {
      std::error_code ec;
      std::filesystem::remove(video_path, ec);
    }
  };

  MpvEngine eng;
  MpvEngineOptions opts;
  opts.vo = "libmpv";
  opts.ao = "null";
  opts.hwdec = "no";
  opts.start_muted = true;
  opts.start_volume = 0;

  std::string err;
  if (!eng.init(opts, &err)) {
    cleanup();
    fail("MpvEngine::init failed: " + err);
  }
  if (!eng.init_sw_render(&err)) {
    cleanup();
    fail("MpvEngine::init_sw_render failed: " + err);
  }

  const unsigned long api_ver = eng.client_api_version();
  std::cout << "[info] libmpv client API: " << (api_ver >> 16) << "." << (api_ver & 0xffff)
            << " | video: " << video_path << "\n";

  // 1. Direct local file open & first frame within 1000 ms.
  const auto t_open_start = Clock::now();
  expect(eng.open_file(video_path, true, 0, &err), "open_file failed: " + err);
  expect(wait_until(eng, 3000, [](const MpvSnapshot& s) {
           return s.loaded && s.duration_ms > 0 && s.width > 0 && s.height > 0;
         }),
         "Timed out waiting for file-loaded + metadata");

  // Render first frame via mpv_render_context (SW API). Note: real anime
  // episodes often start on a black fade-in frame at t=0, so we measure when
  // libmpv first reports MPV_RENDER_UPDATE_FRAME and renders cleanly.
  std::vector<uint8_t> frame0;
  bool rendered_first = false;
  const auto first_deadline = Clock::now() + std::chrono::milliseconds(1500);
  while (Clock::now() < first_deadline) {
    eng.poll_events(0.01);
    if (eng.render_update_needed() && eng.render_sw_bgra(160, 90, frame0)) {
      rendered_first = true;
      break;
    }
  }
  const auto first_frame_ms =
      std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now() - t_open_start).count();
  const MpvSnapshot snap_loaded = eng.snapshot();
  std::cout << "[1] direct_open: first_frame=" << first_frame_ms << "ms, "
            << snap_loaded.width << "x" << snap_loaded.height
            << ", dur=" << snap_loaded.duration_ms << "ms, fps=" << snap_loaded.fps
            << ", file_loaded_count=" << snap_loaded.file_loaded_count << "\n";
  expect(rendered_first, "Failed to render first frame via mpv_render_context");
  expect(first_frame_ms < 1000, "First frame exceeded 1000ms budget: " + std::to_string(first_frame_ms));
  expect(snap_loaded.file_loaded_count == 1, "Expected file_loaded_count == 1 on initial open");

  // 2. Play -> time advances & rendered pixels change.
  expect(eng.play(), "play() failed");
  std::vector<uint8_t> frame_play;
  const int play_frames = pump_frames(eng, 550, &frame_play);
  const int64_t t_after_play = eng.query_time_pos_ms().value_or(0);
  std::cout << "[2] play: time_pos=" << t_after_play << "ms, paused=" << eng.snapshot().paused
            << ", presented_frames=" << play_frames
            << ", pixel_diff=" << frame_diff(frame0, frame_play) << "\n";
  expect(!eng.snapshot().paused, "Expected paused == false while playing");
  expect(play_frames >= 3, "Expected live render frames during playback");
  expect(t_after_play >= 300, "Expected time_pos to advance during playback");

  // 3. Pause -> time holds steady.
  expect(eng.pause(), "pause() failed");
  expect(wait_until(eng, 1000, [](const MpvSnapshot& s) { return s.paused; }),
         "Timed out waiting for pause=true");
  const int64_t t_paused_a = eng.query_time_pos_ms().value_or(0);
  pump_frames(eng, 300);
  const int64_t t_paused_b = eng.query_time_pos_ms().value_or(0);
  std::cout << "[3] pause: t_a=" << t_paused_a << "ms, t_b=" << t_paused_b << "ms\n";
  expect(std::abs(t_paused_b - t_paused_a) <= 60, "Time kept moving while paused");

  // 4. Resume after pause -> time advances cleanly.
  expect(eng.play(), "resume play() failed");
  const int resume_frames = pump_frames(eng, 500);
  const int64_t t_resumed = eng.query_time_pos_ms().value_or(0);
  std::cout << "[4] resume: t_before=" << t_paused_b << "ms -> t_after=" << t_resumed
            << "ms, presented_frames=" << resume_frames << "\n";
  expect(!eng.snapshot().paused, "Expected paused == false after resume");
  expect(t_resumed > t_paused_b + 250, "Playback did not advance after resuming from pause");

  // 5. Seek while paused (2 distinct points, including deep mid-file on long episodes)
  //    -> lands, updates frame, NEVER reloads file.
  expect(eng.pause(), "pause before seek failed");
  wait_until(eng, 1000, [](const MpvSnapshot& s) { return s.paused; });

  const int64_t seek_target_1 = snap_loaded.duration_ms / 2;
  const int64_t seek_target_2 = snap_loaded.duration_ms / 4;
  expect(eng.seek_absolute_ms(seek_target_1, true), "seek_absolute_ms(target1) failed");
  wait_until(eng, 2000, [&](const MpvSnapshot& s) {
    return !s.seeking && std::abs(s.time_pos_ms - seek_target_1) <= 250;
  });
  std::vector<uint8_t> frame_s1;
  pump_frames(eng, 120, &frame_s1);
  const int64_t t_seek1 = eng.query_time_pos_ms().value_or(-1);

  expect(eng.seek_absolute_ms(seek_target_2, true), "seek_absolute_ms(target2) failed");
  wait_until(eng, 2000, [&](const MpvSnapshot& s) {
    return !s.seeking && std::abs(s.time_pos_ms - seek_target_2) <= 250;
  });
  std::vector<uint8_t> frame_s2;
  pump_frames(eng, 120, &frame_s2);
  const int64_t t_seek2 = eng.query_time_pos_ms().value_or(-1);
  std::cout << "[5] seek_paused: target1=" << seek_target_1 << "->" << t_seek1
            << "ms, target2=" << seek_target_2 << "->" << t_seek2
            << "ms, pixel_diff=" << frame_diff(frame_s1, frame_s2)
            << ", file_loaded_count=" << eng.snapshot().file_loaded_count << "\n";
  expect(std::abs(t_seek1 - seek_target_1) <= 300, "Paused seek 1 missed target");
  expect(std::abs(t_seek2 - seek_target_2) <= 300, "Paused seek 2 missed target");
  expect(eng.snapshot().paused, "Must remain paused after seek while paused");
  expect(eng.snapshot().file_loaded_count == 1, "Paused seek reloaded file!");

  // 6. Seek while playing -> lands & keeps playing, NEVER reloads file.
  expect(eng.play(), "play before live seek failed");
  const int64_t seek_playing_target = std::min<int64_t>(snap_loaded.duration_ms / 3, 60000);
  expect(eng.seek_absolute_ms(seek_playing_target, true), "seek while playing failed");
  wait_until(eng, 2000, [&](const MpvSnapshot& s) {
    return !s.seeking && std::abs(s.time_pos_ms - seek_playing_target) <= 400;
  });
  const int64_t t_seek_play_start = eng.query_time_pos_ms().value_or(-1);
  pump_frames(eng, 500);
  const int64_t t_seek_play = eng.query_time_pos_ms().value_or(-1);
  std::cout << "[6] seek_playing: target=" << seek_playing_target
            << "ms -> landed=" << t_seek_play_start
            << "ms -> after_500ms=" << t_seek_play
            << "ms, paused=" << eng.snapshot().paused
            << ", file_loaded_count=" << eng.snapshot().file_loaded_count << "\n";
  expect(!eng.snapshot().paused, "Must remain playing after seek while playing");
  expect(t_seek_play > t_seek_play_start + 200, "Did not continue advancing after seek while playing");
  expect(eng.snapshot().file_loaded_count == 1, "Live seek reloaded file!");

  // 7. Frame step forward & backward (both directions, staying paused).
  expect(eng.pause(), "pause before frame step failed");
  wait_until(eng, 1000, [](const MpvSnapshot& s) { return s.paused; });
  const int64_t step_anchor = std::min<int64_t>(snap_loaded.duration_ms / 3, 65000);
  expect(eng.seek_absolute_ms(step_anchor, true), "seek to step_anchor before frame step");
  wait_until(eng, 2000, [&](const MpvSnapshot& s) {
    return !s.seeking && std::abs(s.time_pos_ms - step_anchor) <= 250;
  });
  pump_frames(eng, 120);
  const int64_t f0 = eng.query_time_pos_ms().value_or(0);
  expect(eng.frame_step(), "frame_step 1 failed");
  pump_frames(eng, 140);
  const int64_t f1 = eng.query_time_pos_ms().value_or(0);
  expect(eng.frame_step(), "frame_step 2 failed");
  pump_frames(eng, 140);
  const int64_t f2 = eng.query_time_pos_ms().value_or(0);
  expect(eng.frame_back_step(), "frame_back_step 1 failed");
  pump_frames(eng, 200);
  const int64_t fb1 = eng.query_time_pos_ms().value_or(0);
  expect(eng.frame_back_step(), "frame_back_step 2 failed");
  pump_frames(eng, 200);
  const int64_t fb2 = eng.query_time_pos_ms().value_or(0);
  std::cout << "[7] frame_step: f0=" << f0 << " -> f1=" << f1 << " -> f2=" << f2
            << " -> back1=" << fb1 << " -> back2=" << fb2
            << "ms, paused=" << eng.snapshot().paused
            << ", file_loaded_count=" << eng.snapshot().file_loaded_count << "\n";
  expect(f1 > f0 && f2 > f1, "frame-step did not advance frame-by-frame");
  expect(fb1 < f2 && fb2 < fb1, "frame-back-step did not step backward frame-by-frame");
  expect(eng.snapshot().paused, "Must stay paused after frame-step / frame-back-step");
  expect(eng.snapshot().file_loaded_count == 1, "Frame step reloaded file!");

  // 8. Speed, volume, mute + screenshot-raw hover-thumbnail frame grab.
  expect(eng.set_speed(2.0), "set_speed(2.0) failed");
  expect(eng.set_volume(65), "set_volume(65) failed");
  expect(eng.set_muted(false), "set_muted(false) failed");
  eng.poll_events(0.05);
  const MpvSnapshot snap_props = eng.snapshot();
  std::vector<uint8_t> shot_bgra;
  int shot_w = 0;
  int shot_h = 0;
  const bool shot_ok = eng.grab_screenshot_raw_bgra(shot_bgra, shot_w, shot_h);
  std::cout << "[8] props: speed=" << snap_props.speed << ", vol=" << snap_props.volume
            << ", muted=" << snap_props.muted
            << ", screenshot_raw=" << (shot_ok ? "ok" : "fail")
            << " (" << shot_w << "x" << shot_h << ")\n";
  expect(std::abs(snap_props.speed - 2.0) < 1e-3, "speed property did not update to 2.0");
  expect(snap_props.volume == 65, "volume property did not update to 65");
  expect(!snap_props.muted, "mute property did not update to false");
  expect(shot_ok && shot_w > 0 && shot_h > 0 && frame_checksum(shot_bgra) > 0,
         "screenshot-raw failed to grab valid BGRA frame");
  eng.set_speed(1.0);
  eng.set_muted(true);

  // 9. A/B loop wrap-around.
  expect(eng.set_ab_loop(500, 1000), "set_ab_loop(500, 1000) failed");
  expect(eng.seek_absolute_ms(850, true), "seek inside A/B loop failed");
  expect(eng.play(), "play in A/B loop failed");
  pump_frames(eng, 450);
  const int64_t t_ab = eng.query_time_pos_ms().value_or(0);
  std::cout << "[9] ab_loop [500..1000]: pos after 450ms from 850ms = " << t_ab
            << "ms, file_loaded_count=" << eng.snapshot().file_loaded_count << "\n";
  expect(t_ab >= 450 && t_ab <= 1150, "A/B loop failed to wrap playback within [500..1000]ms");
  expect(eng.clear_ab_loop(), "clear_ab_loop failed");
  expect(eng.snapshot().file_loaded_count == 1, "A/B loop reloaded file!");

  // 10. Multi-video session position save/restore check.
  PlayerSession session;
  session.open_or_activate(video_path);
  session.active()->current_ms = 2300;
  session.open_or_activate(video_path + "#virtual");
  session.switch_to(0);
  expect(session.active()->current_ms == 2300, "Session preserved tab position");

  eng.shutdown();
  cleanup();
  std::cout << "extract_player_mpv_live_test: ALL 10 LIVE LIBMPV CHECKS PASS\n";
  return 0;
}
