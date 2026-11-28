#pragma once

#include <cstdint>
#include <string>

#include "mpv_capi.hpp"

namespace rp::dashboard::extract {

// Function-pointer table for libmpv. Bound statically when `libmpv-dev` is
// linked, or resolved dynamically from `libmpv.so.2` via `dlopen`.
struct MpvApi {
  unsigned long (*client_api_version)() = nullptr;
  const char* (*error_string)(int error) = nullptr;
  void (*free)(void* data) = nullptr;
  void (*free_node_contents)(mpv_node* node) = nullptr;

  mpv_handle* (*create)() = nullptr;
  int (*initialize)(mpv_handle* ctx) = nullptr;
  void (*terminate_destroy)(mpv_handle* ctx) = nullptr;

  int (*set_option_string)(mpv_handle* ctx, const char* name, const char* data) = nullptr;
  int (*command)(mpv_handle* ctx, const char** args) = nullptr;
  int (*command_async)(mpv_handle* ctx, uint64_t reply_userdata, const char** args) = nullptr;
  int (*command_ret)(mpv_handle* ctx, const char** args, mpv_node* result) = nullptr;

  int (*set_property)(mpv_handle* ctx, const char* name, mpv_format format, void* data) = nullptr;
  int (*set_property_string)(mpv_handle* ctx, const char* name, const char* data) = nullptr;
  int (*get_property)(mpv_handle* ctx, const char* name, mpv_format format, void* data) = nullptr;
  char* (*get_property_string)(mpv_handle* ctx, const char* name) = nullptr;
  int (*observe_property)(mpv_handle* ctx, uint64_t reply_userdata, const char* name,
                          mpv_format format) = nullptr;

  void (*set_wakeup_callback)(mpv_handle* ctx, void (*cb)(void* d), void* d) = nullptr;
  mpv_event* (*wait_event)(mpv_handle* ctx, double timeout) = nullptr;
  int (*request_log_messages)(mpv_handle* ctx, const char* min_level) = nullptr;

  int (*render_context_create)(mpv_render_context** res, mpv_handle* mpv,
                               mpv_render_param* params) = nullptr;
  void (*render_context_set_update_callback)(mpv_render_context* ctx,
                                             mpv_render_update_fn callback,
                                             void* callback_ctx) = nullptr;
  uint64_t (*render_context_update)(mpv_render_context* ctx) = nullptr;
  int (*render_context_render)(mpv_render_context* ctx, mpv_render_param* params) = nullptr;
  void (*render_context_report_swap)(mpv_render_context* ctx) = nullptr;
  void (*render_context_free)(mpv_render_context* ctx) = nullptr;

  bool loaded() const { return create != nullptr && initialize != nullptr; }
};

// Loads (once per process) and returns the libmpv API table.
// On failure, returns nullptr and populates `error_out` if non-null.
const MpvApi* load_mpv_api(std::string* error_out = nullptr);

}  // namespace rp::dashboard::extract
