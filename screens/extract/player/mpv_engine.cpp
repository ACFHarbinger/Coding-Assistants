#include "mpv_engine.hpp"

#include <algorithm>
#include <cstdlib>
#include <clocale>
#include <cmath>
#include <cstdio>
#include <cstring>

#include "shortcuts.hpp"

namespace rp::dashboard::extract {

namespace {

std::string format_seconds(int64_t ms) {
  const double sec = static_cast<double>(std::max<int64_t>(0, ms)) / 1000.0;
  char buf[64];
  std::snprintf(buf, sizeof(buf), "%.6f", sec);
  return std::string(buf);
}

std::string format_signed_seconds(int64_t delta_ms) {
  const double sec = static_cast<double>(delta_ms) / 1000.0;
  char buf[64];
  std::snprintf(buf, sizeof(buf), "%.6f", sec);
  return std::string(buf);
}

}  // namespace

MpvEngine::~MpvEngine() { shutdown(); }

bool MpvEngine::init(const MpvEngineOptions& opts, std::string* error_out) {
  shutdown();

  std::string load_err;
  api_ = load_mpv_api(&load_err);
  if (!api_) {
    if (error_out) *error_out = load_err;
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.last_error = load_err;
    return false;
  }

  // libmpv requires C numeric locale (especially when hosted inside Qt).
  std::setlocale(LC_NUMERIC, "C");

  mpv_ = api_->create();
  if (!mpv_) {
    const std::string msg = "mpv_create() failed";
    if (error_out) *error_out = msg;
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.last_error = msg;
    return false;
  }

  // Core native player options: direct file playback, exact seeks, never close at EOF.
  api_->set_option_string(mpv_, "config", "no");
  api_->set_option_string(mpv_, "terminal", "no");
  api_->set_option_string(mpv_, "osc", "no");
  api_->set_option_string(mpv_, "osd-level", "0");
  api_->set_option_string(mpv_, "ytdl", "no");
  api_->set_option_string(mpv_, "input-default-bindings", "no");
  api_->set_option_string(mpv_, "input-vo-keyboard", "no");
  api_->set_option_string(mpv_, "hr-seek", "yes");
  api_->set_option_string(mpv_, "hr-seek-framedrop", "no");
  api_->set_option_string(mpv_, "keep-open", "yes");
  api_->set_option_string(mpv_, "idle", "yes");
  api_->set_option_string(mpv_, "vo", opts.vo.c_str());
  api_->set_option_string(mpv_, "ao", opts.ao.c_str());
  {
    const char* env_hwdec = std::getenv("RP_DASHBOARD_HWDEC");
    const std::string hw = (env_hwdec && *env_hwdec) ? env_hwdec : opts.hwdec;
    api_->set_option_string(mpv_, "hwdec", hw.c_str());
  }
  if (opts.subtitles_off) {
    api_->set_option_string(mpv_, "sid", "no");
    api_->set_option_string(mpv_, "sub-auto", "no");
  }
  api_->set_option_string(mpv_, "pause", "yes");

  const int init_vol = std::clamp(opts.start_volume, 0, 100);
  const std::string vol_str = std::to_string(init_vol);
  api_->set_option_string(mpv_, "volume", vol_str.c_str());
  api_->set_option_string(mpv_, "mute", opts.start_muted ? "yes" : "no");

  const int rc = api_->initialize(mpv_);
  if (rc < 0) {
    const std::string msg =
        std::string("mpv_initialize() failed: ") + api_->error_string(rc);
    api_->terminate_destroy(mpv_);
    mpv_ = nullptr;
    if (error_out) *error_out = msg;
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.last_error = msg;
    return false;
  }

  api_->observe_property(mpv_, 1, "time-pos", MPV_FORMAT_DOUBLE);
  api_->observe_property(mpv_, 2, "duration", MPV_FORMAT_DOUBLE);
  api_->observe_property(mpv_, 3, "pause", MPV_FORMAT_FLAG);
  api_->observe_property(mpv_, 4, "eof-reached", MPV_FORMAT_FLAG);
  api_->observe_property(mpv_, 5, "speed", MPV_FORMAT_DOUBLE);
  api_->observe_property(mpv_, 6, "volume", MPV_FORMAT_DOUBLE);
  api_->observe_property(mpv_, 7, "mute", MPV_FORMAT_FLAG);
  api_->observe_property(mpv_, 8, "seeking", MPV_FORMAT_FLAG);
  api_->observe_property(mpv_, 9, "width", MPV_FORMAT_INT64);
  api_->observe_property(mpv_, 10, "height", MPV_FORMAT_INT64);
  api_->observe_property(mpv_, 11, "container-fps", MPV_FORMAT_DOUBLE);
  api_->observe_property(mpv_, 12, "estimated-vf-fps", MPV_FORMAT_DOUBLE);

  api_->set_wakeup_callback(mpv_, &MpvEngine::on_mpv_wakeup, this);

  {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_ = MpvSnapshot{};
    state_.initialized = true;
    state_.volume = init_vol;
    state_.muted = opts.start_muted;
  }
  return true;
}

void MpvEngine::shutdown() {
  destroy_render_context();
  if (mpv_ && api_) {
    api_->set_wakeup_callback(mpv_, nullptr, nullptr);
    api_->terminate_destroy(mpv_);
    mpv_ = nullptr;
  }
  std::lock_guard<std::mutex> lock(state_mu_);
  state_.initialized = false;
  state_.loaded = false;
}

unsigned long MpvEngine::client_api_version() const {
  return api_ && api_->client_api_version ? api_->client_api_version() : 0;
}

bool MpvEngine::init_opengl_render(void* (*get_proc_address)(void*, const char*), void* ctx,
                                   std::string* error_out) {
  if (!mpv_ || !api_) {
    if (error_out) *error_out = "MpvEngine not initialized";
    return false;
  }
  destroy_render_context();

  mpv_opengl_init_params gl_init{};
  gl_init.get_proc_address = get_proc_address;
  gl_init.get_proc_address_ctx = ctx;

  mpv_render_param params[] = {
      {MPV_RENDER_PARAM_API_TYPE, const_cast<char*>(MPV_RENDER_API_TYPE_OPENGL)},
      {MPV_RENDER_PARAM_OPENGL_INIT_PARAMS, &gl_init},
      {MPV_RENDER_PARAM_INVALID, nullptr},
  };

  const int rc = api_->render_context_create(&render_ctx_, mpv_, params);
  if (rc < 0 || !render_ctx_) {
    const std::string msg =
        std::string("mpv_render_context_create(opengl) failed: ") + api_->error_string(rc);
    render_ctx_ = nullptr;
    if (error_out) *error_out = msg;
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.last_error = msg;
    return false;
  }
  render_is_sw_ = false;
  api_->render_context_set_update_callback(render_ctx_, &MpvEngine::on_mpv_render_update, this);
  return true;
}

bool MpvEngine::init_sw_render(std::string* error_out) {
  if (!mpv_ || !api_) {
    if (error_out) *error_out = "MpvEngine not initialized";
    return false;
  }
  destroy_render_context();

  mpv_render_param params[] = {
      {MPV_RENDER_PARAM_API_TYPE, const_cast<char*>(MPV_RENDER_API_TYPE_SW)},
      {MPV_RENDER_PARAM_INVALID, nullptr},
  };

  const int rc = api_->render_context_create(&render_ctx_, mpv_, params);
  if (rc < 0 || !render_ctx_) {
    const std::string msg =
        std::string("mpv_render_context_create(sw) failed: ") + api_->error_string(rc);
    render_ctx_ = nullptr;
    if (error_out) *error_out = msg;
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.last_error = msg;
    return false;
  }
  render_is_sw_ = true;
  api_->render_context_set_update_callback(render_ctx_, &MpvEngine::on_mpv_render_update, this);
  return true;
}

void MpvEngine::destroy_render_context() {
  if (render_ctx_ && api_) {
    api_->render_context_set_update_callback(render_ctx_, nullptr, nullptr);
    api_->render_context_free(render_ctx_);
    render_ctx_ = nullptr;
    render_is_sw_ = false;
  }
}

bool MpvEngine::render_update_needed() const {
  if (!render_ctx_ || !api_) return false;
  const uint64_t flags = api_->render_context_update(render_ctx_);
  return (flags & MPV_RENDER_UPDATE_FRAME) != 0;
}

bool MpvEngine::render_opengl(int fbo, int width, int height, bool flip_y) {
  if (!render_ctx_ || !api_ || render_is_sw_ || width <= 0 || height <= 0) {
    return false;
  }
  mpv_opengl_fbo mpfbo{fbo, width, height, 0};
  int flip = flip_y ? 1 : 0;
  mpv_render_param params[] = {
      {MPV_RENDER_PARAM_OPENGL_FBO, &mpfbo},
      {MPV_RENDER_PARAM_FLIP_Y, &flip},
      {MPV_RENDER_PARAM_INVALID, nullptr},
  };
  return api_->render_context_render(render_ctx_, params) >= 0;
}

bool MpvEngine::render_sw_bgra(int width, int height, std::vector<uint8_t>& out_bgra) {
  if (!render_ctx_ || !api_ || !render_is_sw_ || width <= 0 || height <= 0) {
    return false;
  }
  const size_t stride = static_cast<size_t>(width) * 4;
  out_bgra.assign(stride * static_cast<size_t>(height), 0);
  int size[2] = {width, height};
  char fmt[] = "bgra";
  size_t stride_val = stride;
  mpv_render_param params[] = {
      {MPV_RENDER_PARAM_SW_SIZE, size},
      {MPV_RENDER_PARAM_SW_FORMAT, fmt},
      {MPV_RENDER_PARAM_SW_STRIDE, &stride_val},
      {MPV_RENDER_PARAM_SW_POINTER, out_bgra.data()},
      {MPV_RENDER_PARAM_INVALID, nullptr},
  };
  const int rc = api_->render_context_render(render_ctx_, params);
  if (rc >= 0) {
    api_->render_context_report_swap(render_ctx_);
    return true;
  }
  return false;
}

void MpvEngine::report_swap() {
  if (render_ctx_ && api_) {
    api_->render_context_report_swap(render_ctx_);
  }
}

void MpvEngine::set_render_update_callback(std::function<void()> cb) {
  std::lock_guard<std::mutex> lock(cb_mu_);
  render_update_cb_ = std::move(cb);
}

void MpvEngine::set_wakeup_callback(std::function<void()> cb) {
  std::lock_guard<std::mutex> lock(cb_mu_);
  wakeup_cb_ = std::move(cb);
}

void MpvEngine::set_state_changed_callback(std::function<void(const MpvSnapshot&)> cb) {
  std::lock_guard<std::mutex> lock(cb_mu_);
  state_changed_cb_ = std::move(cb);
}

void MpvEngine::on_mpv_render_update(void* ctx) {
  auto* self = static_cast<MpvEngine*>(ctx);
  std::function<void()> cb;
  {
    std::lock_guard<std::mutex> lock(self->cb_mu_);
    cb = self->render_update_cb_;
  }
  if (cb) cb();
}

void MpvEngine::on_mpv_wakeup(void* ctx) {
  auto* self = static_cast<MpvEngine*>(ctx);
  std::function<void()> cb;
  {
    std::lock_guard<std::mutex> lock(self->cb_mu_);
    cb = self->wakeup_cb_;
  }
  if (cb) cb();
}

bool MpvEngine::open_file(const std::string& path, bool start_paused, int64_t initial_pos_ms,
                          std::string* error_out) {
  if (!mpv_ || !api_) {
    if (error_out) *error_out = "MpvEngine not initialized";
    return false;
  }
  if (path.empty()) {
    if (error_out) *error_out = "Empty video path";
    return false;
  }

  int pause_flag = start_paused ? 1 : 0;
  api_->set_property(mpv_, "pause", MPV_FORMAT_FLAG, &pause_flag);

  // Set start offset before loadfile so libmpv seeks directly on demux open.
  if (initial_pos_ms > 0) {
    const std::string start_opt = format_seconds(initial_pos_ms);
    api_->set_property_string(mpv_, "start", start_opt.c_str());
  } else {
    api_->set_property_string(mpv_, "start", "none");
  }

  const std::string header =
      http_authorization_.empty() ? std::string() : "Authorization: " + http_authorization_;
  api_->set_property_string(mpv_, "http-header-fields", header.c_str());

  const char* cmd[] = {"loadfile", path.c_str(), "replace", nullptr};
  const int rc = api_->command(mpv_, cmd);
  if (rc < 0) {
    const std::string msg =
        std::string("loadfile failed: ") + api_->error_string(rc);
    if (error_out) *error_out = msg;
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.last_error = msg;
    return false;
  }

  {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.current_path = path;
    state_.loaded = false;
    state_.paused = start_paused;
    state_.eof_reached = false;
    state_.time_pos_ms = std::max<int64_t>(0, initial_pos_ms);
    state_.last_error.clear();
  }
  return true;
}

bool MpvEngine::stop() {
  if (!mpv_ || !api_) return false;
  const char* cmd[] = {"stop", nullptr};
  const int rc = api_->command(mpv_, cmd);
  {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.loaded = false;
    state_.current_path.clear();
    state_.time_pos_ms = 0;
    state_.duration_ms = 0;
  }
  return rc >= 0;
}

bool MpvEngine::play() {
  if (!mpv_ || !api_) return false;
  // If parked at EOF with keep-open=yes, rewind to start (or A-loop start) before resuming.
  int eof = 0;
  if (api_->get_property(mpv_, "eof-reached", MPV_FORMAT_FLAG, &eof) >= 0 && eof != 0) {
    int64_t restart_ms = 0;
    {
      std::lock_guard<std::mutex> lock(state_mu_);
      if (state_.ab_loop_a_ms.has_value()) {
        restart_ms = *state_.ab_loop_a_ms;
      }
    }
    seek_absolute_ms(restart_ms, true);
  }
  return set_paused(false);
}

bool MpvEngine::pause() { return set_paused(true); }

bool MpvEngine::set_paused(bool paused) {
  if (!mpv_ || !api_) return false;
  int flag = paused ? 1 : 0;
  const int rc = api_->set_property(mpv_, "pause", MPV_FORMAT_FLAG, &flag);
  if (rc >= 0) {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.paused = paused;
  }
  return rc >= 0;
}

bool MpvEngine::toggle_pause() {
  bool currently_paused = true;
  {
    std::lock_guard<std::mutex> lock(state_mu_);
    currently_paused = state_.paused;
  }
  return currently_paused ? play() : pause();
}

bool MpvEngine::seek_absolute_ms(int64_t ms, bool exact) {
  if (!mpv_ || !api_) return false;
  int64_t target = std::max<int64_t>(0, ms);
  {
    std::lock_guard<std::mutex> lock(state_mu_);
    if (state_.duration_ms > 0) {
      target = std::min(target, state_.duration_ms);
    }
  }
  const std::string sec = format_seconds(target);
  const char* mode = exact ? "absolute+exact" : "absolute+keyframes";
  const char* cmd[] = {"seek", sec.c_str(), mode, nullptr};
  const int rc = api_->command(mpv_, cmd);
  if (rc >= 0) {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.time_pos_ms = target;
    state_.eof_reached = false;
  }
  return rc >= 0;
}

bool MpvEngine::seek_relative_ms(int64_t delta_ms, bool exact) {
  if (!mpv_ || !api_) return false;
  const std::string sec = format_signed_seconds(delta_ms);
  const char* mode = exact ? "relative+exact" : "relative+keyframes";
  const char* cmd[] = {"seek", sec.c_str(), mode, nullptr};
  const int rc = api_->command(mpv_, cmd);
  return rc >= 0;
}

bool MpvEngine::frame_step() {
  if (!mpv_ || !api_) return false;
  const char* cmd[] = {"frame-step", nullptr};
  const int rc = api_->command(mpv_, cmd);
  if (rc >= 0) {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.paused = true;
  }
  return rc >= 0;
}

bool MpvEngine::frame_back_step() {
  if (!mpv_ || !api_) return false;
  const char* cmd[] = {"frame-back-step", nullptr};
  const int rc = api_->command(mpv_, cmd);
  if (rc >= 0) {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.paused = true;
  }
  return rc >= 0;
}

bool MpvEngine::set_speed(double speed) {
  if (!mpv_ || !api_) return false;
  double clamped = clamp_playback_speed(speed);
  const int rc = api_->set_property(mpv_, "speed", MPV_FORMAT_DOUBLE, &clamped);
  if (rc >= 0) {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.speed = clamped;
  }
  return rc >= 0;
}

bool MpvEngine::set_volume(int volume) {
  if (!mpv_ || !api_) return false;
  const int clamped = std::clamp(volume, 0, 100);
  double vol_d = static_cast<double>(clamped);
  const int rc = api_->set_property(mpv_, "volume", MPV_FORMAT_DOUBLE, &vol_d);
  if (rc >= 0) {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.volume = clamped;
  }
  return rc >= 0;
}

bool MpvEngine::set_muted(bool muted) {
  if (!mpv_ || !api_) return false;
  int flag = muted ? 1 : 0;
  const int rc = api_->set_property(mpv_, "mute", MPV_FORMAT_FLAG, &flag);
  if (rc >= 0) {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.muted = muted;
  }
  return rc >= 0;
}

std::vector<std::pair<int64_t, std::string>> MpvEngine::subtitle_tracks() const {
  std::vector<std::pair<int64_t, std::string>> out;
  if (!mpv_ || !api_) return out;
  auto get = [this](const std::string& name) -> std::string {
    char* v = api_->get_property_string(mpv_, name.c_str());
    if (!v) return {};
    std::string r(v);
    api_->free(v);
    return r;
  };
  int64_t count = 0;
  if (api_->get_property(mpv_, "track-list/count", MPV_FORMAT_INT64, &count) < 0) return out;
  for (int64_t i = 0; i < count; ++i) {
    const std::string base = "track-list/" + std::to_string(i) + "/";
    if (get(base + "type") != "sub") continue;
    const std::string id_s = get(base + "id");
    if (id_s.empty()) continue;
    std::string label = "#" + id_s;
    const std::string lang = get(base + "lang");
    const std::string title = get(base + "title");
    if (!lang.empty()) label += " " + lang;
    if (!title.empty()) label += " - " + title;
    out.emplace_back(std::stoll(id_s), label);
  }
  return out;
}

int64_t MpvEngine::current_subtitle_track() const {
  if (!mpv_ || !api_) return 0;
  int64_t id = 0;
  if (api_->get_property(mpv_, "sid", MPV_FORMAT_INT64, &id) < 0) return 0;  // "no"
  return id;
}

bool MpvEngine::set_subtitle_track(int64_t id) {
  if (!mpv_ || !api_) return false;
  if (id <= 0) return api_->set_property_string(mpv_, "sid", "no") >= 0;
  return api_->set_property(mpv_, "sid", MPV_FORMAT_INT64, &id) >= 0;
}

bool MpvEngine::set_ab_loop(std::optional<int64_t> a_ms, std::optional<int64_t> b_ms) {
  if (!mpv_ || !api_) return false;
  int rc_a = 0;
  int rc_b = 0;
  if (a_ms.has_value()) {
    const std::string s = format_seconds(*a_ms);
    rc_a = api_->set_property_string(mpv_, "ab-loop-a", s.c_str());
  } else {
    rc_a = api_->set_property_string(mpv_, "ab-loop-a", "no");
  }
  if (b_ms.has_value()) {
    const std::string s = format_seconds(*b_ms);
    rc_b = api_->set_property_string(mpv_, "ab-loop-b", s.c_str());
  } else {
    rc_b = api_->set_property_string(mpv_, "ab-loop-b", "no");
  }
  {
    std::lock_guard<std::mutex> lock(state_mu_);
    state_.ab_loop_a_ms = a_ms;
    state_.ab_loop_b_ms = b_ms;
  }
  return rc_a >= 0 && rc_b >= 0;
}

bool MpvEngine::clear_ab_loop() { return set_ab_loop(std::nullopt, std::nullopt); }

bool MpvEngine::grab_screenshot_raw_bgra(std::vector<uint8_t>& out_bgra, int& out_width,
                                         int& out_height) {
  if (!mpv_ || !api_) return false;
  const char* cmd[] = {"screenshot-raw", "video", nullptr};
  mpv_node result{};
  const int rc = api_->command_ret(mpv_, cmd, &result);
  if (rc < 0) {
    return false;
  }

  bool ok = false;
  if (result.format == MPV_FORMAT_NODE_MAP && result.u.list != nullptr) {
    int64_t w = 0;
    int64_t h = 0;
    int64_t stride = 0;
    const uint8_t* data = nullptr;
    size_t data_size = 0;
    for (int i = 0; i < result.u.list->num; ++i) {
      const char* key = result.u.list->keys[i];
      const mpv_node& val = result.u.list->values[i];
      if (!key) continue;
      if (std::strcmp(key, "w") == 0 && val.format == MPV_FORMAT_INT64) {
        w = val.u.int64;
      } else if (std::strcmp(key, "h") == 0 && val.format == MPV_FORMAT_INT64) {
        h = val.u.int64;
      } else if (std::strcmp(key, "stride") == 0 && val.format == MPV_FORMAT_INT64) {
        stride = val.u.int64;
      } else if (std::strcmp(key, "data") == 0 && val.format == MPV_FORMAT_BYTE_ARRAY &&
                 val.u.ba != nullptr) {
        data = static_cast<const uint8_t*>(val.u.ba->data);
        data_size = val.u.ba->size;
      }
    }
    if (w > 0 && h > 0 && stride >= w * 4 && data != nullptr &&
        data_size >= static_cast<size_t>(stride * h)) {
      out_width = static_cast<int>(w);
      out_height = static_cast<int>(h);
      out_bgra.resize(static_cast<size_t>(w * h * 4));
      for (int64_t row = 0; row < h; ++row) {
        std::memcpy(out_bgra.data() + static_cast<size_t>(row * w * 4),
                    data + static_cast<size_t>(row * stride), static_cast<size_t>(w * 4));
      }
      ok = true;
    }
  }
  api_->free_node_contents(&result);
  return ok;
}

int MpvEngine::poll_events(double first_timeout_sec) {
  if (!mpv_ || !api_) return 0;
  int processed = 0;
  double timeout = first_timeout_sec;
  while (true) {
    mpv_event* ev = api_->wait_event(mpv_, timeout);
    timeout = 0.0;
    if (!ev || ev->event_id == MPV_EVENT_NONE) {
      break;
    }
    handle_event(*ev);
    ++processed;
  }
  if (processed > 0) {
    std::function<void(const MpvSnapshot&)> cb;
    {
      std::lock_guard<std::mutex> lock(cb_mu_);
      cb = state_changed_cb_;
    }
    if (cb) {
      cb(snapshot());
    }
  }
  return processed;
}

void MpvEngine::handle_event(const mpv_event& ev) {
  std::lock_guard<std::mutex> lock(state_mu_);
  switch (ev.event_id) {
    case MPV_EVENT_START_FILE:
      ++state_.start_file_count;
      break;
    case MPV_EVENT_FILE_LOADED:
      ++state_.file_loaded_count;
      state_.loaded = true;
      state_.last_error.clear();
      refresh_metadata_locked();
      break;
    case MPV_EVENT_SEEK:
      ++state_.seek_count;
      state_.seeking = true;
      break;
    case MPV_EVENT_PLAYBACK_RESTART:
      ++state_.playback_restart_count;
      state_.seeking = false;
      refresh_metadata_locked();
      break;
    case MPV_EVENT_END_FILE:
      if (ev.data) {
        const auto* ef = static_cast<const mpv_event_end_file*>(ev.data);
        if (ef->reason == MPV_END_FILE_REASON_ERROR) {
          state_.last_error = std::string("Media Player Error: ") +
                              api_->error_string(ef->error);
          state_.loaded = false;
        }
      }
      break;
    case MPV_EVENT_PROPERTY_CHANGE:
      if (ev.data) {
        handle_property_change(*static_cast<const mpv_event_property*>(ev.data));
      }
      break;
    default:
      break;
  }
}

void MpvEngine::handle_property_change(const mpv_event_property& prop) {
  if (!prop.name || !prop.data) return;
  if (std::strcmp(prop.name, "time-pos") == 0 && prop.format == MPV_FORMAT_DOUBLE) {
    const double sec = *static_cast<const double*>(prop.data);
    if (std::isfinite(sec) && sec >= 0.0) {
      state_.time_pos_ms = static_cast<int64_t>(std::llround(sec * 1000.0));
    }
  } else if (std::strcmp(prop.name, "duration") == 0 && prop.format == MPV_FORMAT_DOUBLE) {
    const double sec = *static_cast<const double*>(prop.data);
    if (std::isfinite(sec) && sec >= 0.0) {
      state_.duration_ms = static_cast<int64_t>(std::llround(sec * 1000.0));
    }
  } else if (std::strcmp(prop.name, "pause") == 0 && prop.format == MPV_FORMAT_FLAG) {
    state_.paused = (*static_cast<const int*>(prop.data)) != 0;
  } else if (std::strcmp(prop.name, "eof-reached") == 0 && prop.format == MPV_FORMAT_FLAG) {
    state_.eof_reached = (*static_cast<const int*>(prop.data)) != 0;
  } else if (std::strcmp(prop.name, "speed") == 0 && prop.format == MPV_FORMAT_DOUBLE) {
    const double spd = *static_cast<const double*>(prop.data);
    if (std::isfinite(spd) && spd > 0.0) {
      state_.speed = spd;
    }
  } else if (std::strcmp(prop.name, "volume") == 0 && prop.format == MPV_FORMAT_DOUBLE) {
    const double vol = *static_cast<const double*>(prop.data);
    if (std::isfinite(vol)) {
      state_.volume = static_cast<int>(std::clamp(std::llround(vol), 0LL, 100LL));
    }
  } else if (std::strcmp(prop.name, "mute") == 0 && prop.format == MPV_FORMAT_FLAG) {
    state_.muted = (*static_cast<const int*>(prop.data)) != 0;
  } else if (std::strcmp(prop.name, "seeking") == 0 && prop.format == MPV_FORMAT_FLAG) {
    state_.seeking = (*static_cast<const int*>(prop.data)) != 0;
  } else if (std::strcmp(prop.name, "width") == 0 && prop.format == MPV_FORMAT_INT64) {
    state_.width = static_cast<int>(*static_cast<const int64_t*>(prop.data));
  } else if (std::strcmp(prop.name, "height") == 0 && prop.format == MPV_FORMAT_INT64) {
    state_.height = static_cast<int>(*static_cast<const int64_t*>(prop.data));
  } else if (std::strcmp(prop.name, "container-fps") == 0 && prop.format == MPV_FORMAT_DOUBLE) {
    const double f = *static_cast<const double*>(prop.data);
    if (std::isfinite(f) && f > 0.0) {
      state_.fps = f;
    }
  } else if (std::strcmp(prop.name, "estimated-vf-fps") == 0 && prop.format == MPV_FORMAT_DOUBLE) {
    const double f = *static_cast<const double*>(prop.data);
    if (state_.fps <= 0.0 && std::isfinite(f) && f > 0.0) {
      state_.fps = f;
    }
  }
}

void MpvEngine::refresh_metadata_locked() {
  if (!mpv_ || !api_) return;
  double d = 0.0;
  if (api_->get_property(mpv_, "duration", MPV_FORMAT_DOUBLE, &d) >= 0 &&
      std::isfinite(d) && d >= 0.0) {
    state_.duration_ms = static_cast<int64_t>(std::llround(d * 1000.0));
  }
  double t = 0.0;
  if (api_->get_property(mpv_, "time-pos", MPV_FORMAT_DOUBLE, &t) >= 0 &&
      std::isfinite(t) && t >= 0.0) {
    state_.time_pos_ms = static_cast<int64_t>(std::llround(t * 1000.0));
  }
  int64_t w = 0;
  int64_t h = 0;
  if (api_->get_property(mpv_, "width", MPV_FORMAT_INT64, &w) >= 0 && w > 0) {
    state_.width = static_cast<int>(w);
  }
  if (api_->get_property(mpv_, "height", MPV_FORMAT_INT64, &h) >= 0 && h > 0) {
    state_.height = static_cast<int>(h);
  }
  double fps = 0.0;
  if (api_->get_property(mpv_, "container-fps", MPV_FORMAT_DOUBLE, &fps) >= 0 &&
      std::isfinite(fps) && fps > 0.0) {
    state_.fps = fps;
  } else if (api_->get_property(mpv_, "estimated-vf-fps", MPV_FORMAT_DOUBLE, &fps) >= 0 &&
             std::isfinite(fps) && fps > 0.0) {
    state_.fps = fps;
  }
}

std::optional<int64_t> MpvEngine::query_time_pos_ms() const {
  if (!mpv_ || !api_) return std::nullopt;
  double sec = 0.0;
  if (api_->get_property(mpv_, "time-pos", MPV_FORMAT_DOUBLE, &sec) >= 0 &&
      std::isfinite(sec) && sec >= 0.0) {
    return static_cast<int64_t>(std::llround(sec * 1000.0));
  }
  return std::nullopt;
}

MpvSnapshot MpvEngine::snapshot() const {
  std::lock_guard<std::mutex> lock(state_mu_);
  return state_;
}

}  // namespace rp::dashboard::extract
