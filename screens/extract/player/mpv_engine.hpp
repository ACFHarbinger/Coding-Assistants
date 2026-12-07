#pragma once

#include <atomic>
#include <cstdint>
#include <functional>
#include <mutex>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "mpv_capi.hpp"
#include "mpv_loader.hpp"

namespace rp::dashboard::extract {

struct MpvEngineOptions {
  // Video output: "libmpv" (default for render API in Qt QOpenGLWidget or SW
  // tests), or "null" / "gpu" for standalone diagnostics.
  std::string vo = "libmpv";
  // Audio output: "auto" for desktop playback, "null" for headless/ctest runs.
  std::string ao = "auto";
  // Hardware decoding preference. Default "no": "auto-safe" produced heavy
  // block noise on the overseer's NVIDIA + AMD (Wayland) machine through the GL
  // interop. Override with env RP_DASHBOARD_HWDEC (e.g. "auto-safe", "nvdec-copy").
  std::string hwdec = "no";
  // Subtitles off by default; the player's Subtitles menu turns a track on.
  bool subtitles_off = true;
  // Start muted by default (matches Image-Toolkit parity row 28).
  bool start_muted = true;
  int start_volume = 0;
};

struct MpvSnapshot {
  bool initialized = false;
  bool loaded = false;
  std::string current_path;

  int64_t time_pos_ms = 0;
  int64_t duration_ms = 0;
  double fps = 0.0;
  int width = 0;
  int height = 0;

  bool paused = true;
  bool eof_reached = false;
  bool seeking = false;
  double speed = 1.0;
  int volume = 0;
  bool muted = true;

  std::optional<int64_t> ab_loop_a_ms;
  std::optional<int64_t> ab_loop_b_ms;

  // Diagnostic counters: prove seeking never triggers a file reload.
  uint64_t start_file_count = 0;
  uint64_t file_loaded_count = 0;
  uint64_t seek_count = 0;
  uint64_t playback_restart_count = 0;

  std::string last_error;
};

// Qt-free, thread-safe libmpv controller used by both `MpvWidget` (Qt 6 OpenGL
// render API) and headless/live C++ integration tests (SW render API).
//
// Core invariants (docs/archive/planning/native-dashboard-plan.md & #217):
//   - Opens the local source file directly: no proxy, no `/extract/preview`.
//   - `hr-seek=yes`, `keep-open=yes`.
//   - Seeking (`seek_absolute_ms`, `seek_relative_ms`, `frame_step`,
//     `frame_back_step`) NEVER reloads or re-opens the file.
class MpvEngine {
 public:
  MpvEngine() = default;
  ~MpvEngine();

  MpvEngine(const MpvEngine&) = delete;
  MpvEngine& operator=(const MpvEngine&) = delete;

  bool init(const MpvEngineOptions& opts = {}, std::string* error_out = nullptr);
  void shutdown();

  bool is_initialized() const { return mpv_ != nullptr; }
  unsigned long client_api_version() const;

  // Render API setup (call after `init()` when `opts.vo == "libmpv"`).
  bool init_opengl_render(void* (*get_proc_address)(void*, const char*), void* ctx,
                          std::string* error_out = nullptr);
  bool init_sw_render(std::string* error_out = nullptr);
  void destroy_render_context();
  bool has_render_context() const { return render_ctx_ != nullptr; }

  // Called by Qt `QOpenGLWidget::paintGL` (OpenGL mode) or headless tests (SW mode).
  bool render_update_needed() const;
  bool render_opengl(int fbo, int width, int height, bool flip_y = true);
  bool render_sw_bgra(int width, int height, std::vector<uint8_t>& out_bgra);
  void report_swap();

  // Registers callbacks (invoked from libmpv worker threads — marshal to GUI thread!).
  void set_render_update_callback(std::function<void()> cb);
  void set_wakeup_callback(std::function<void()> cb);

  // `Authorization` header value sent when the next opened source is an HTTP URL
  // (the control server's clips). Empty sends none.
  void set_http_authorization(const std::string& value) { http_authorization_ = value; }
  const std::string& http_authorization() const { return http_authorization_; }

  // Direct local file open (only place `loadfile` is ever called).
  bool open_file(const std::string& path, bool start_paused = true,
                 int64_t initial_pos_ms = 0, std::string* error_out = nullptr);
  bool stop();

  // Transport controls (never reload the file).
  bool play();
  bool pause();
  bool set_paused(bool paused);
  bool toggle_pause();

  // Seeking (strictly uses libmpv `seek`, never `loadfile`).
  bool seek_absolute_ms(int64_t ms, bool exact = true);
  bool seek_relative_ms(int64_t delta_ms, bool exact = true);

  // Frame stepping both ways (pauses cleanly).
  bool frame_step();
  bool frame_back_step();

  // Playback rate (0.25x - 4.0x), volume (0 - 100), mute.
  bool set_speed(double speed);
  bool set_volume(int volume);
  bool set_muted(bool muted);

  // A/B loop control.
  bool set_ab_loop(std::optional<int64_t> a_ms, std::optional<int64_t> b_ms);
  bool clear_ab_loop();

  // Subtitle tracks: (mpv track id, label). set_subtitle_track(0) turns them off.
  std::vector<std::pair<int64_t, std::string>> subtitle_tracks() const;
  int64_t current_subtitle_track() const;
  bool set_subtitle_track(int64_t id);

  // Captures the current displayed video frame as BGRA pixels using `screenshot-raw`
  // (works even in OpenGL mode without touching the GL context, useful for hover
  // thumbnails or verification).
  bool grab_screenshot_raw_bgra(std::vector<uint8_t>& out_bgra, int& out_width, int& out_height);

  // Drains pending libmpv events and updates the internal snapshot.
  // Returns number of events processed.
  int poll_events(double first_timeout_sec = 0.0);

  // Directly queries libmpv for the freshest time-pos in milliseconds.
  std::optional<int64_t> query_time_pos_ms() const;

  // Returns a thread-safe copy of the latest engine state.
  MpvSnapshot snapshot() const;

  // Event callback fired synchronously inside `poll_events()` whenever state changes.
  void set_state_changed_callback(std::function<void(const MpvSnapshot&)> cb);

 private:
  static void on_mpv_render_update(void* ctx);
  static void on_mpv_wakeup(void* ctx);

  void handle_event(const mpv_event& ev);
  void handle_property_change(const mpv_event_property& prop);
  void refresh_metadata_locked();

  const MpvApi* api_ = nullptr;
  mpv_handle* mpv_ = nullptr;
  std::string http_authorization_;
  mpv_render_context* render_ctx_ = nullptr;
  bool render_is_sw_ = false;

  mutable std::mutex state_mu_;
  MpvSnapshot state_;

  std::mutex cb_mu_;
  std::function<void()> render_update_cb_;
  std::function<void()> wakeup_cb_;
  std::function<void(const MpvSnapshot&)> state_changed_cb_;
};

}  // namespace rp::dashboard::extract
