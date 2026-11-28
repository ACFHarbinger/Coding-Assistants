#include "mpv_loader.hpp"

#include <mutex>

#if !defined(RP_DASHBOARD_HAS_MPV_DEV) || !RP_DASHBOARD_HAS_MPV_DEV
#include <dlfcn.h>
#endif

namespace rp::dashboard::extract {

namespace {

#if !defined(RP_DASHBOARD_HAS_MPV_DEV) || !RP_DASHBOARD_HAS_MPV_DEV
template <typename Fn>
bool bind_symbol(void* handle, const char* name, Fn& out, std::string& err) {
  void* sym = dlsym(handle, name);
  if (!sym) {
    err = std::string("Missing libmpv symbol: ") + name;
    return false;
  }
  // POSIX guarantees dlsym void* -> function pointer conversion.
  out = reinterpret_cast<Fn>(sym);
  return true;
}
#endif

}  // namespace

const MpvApi* load_mpv_api(std::string* error_out) {
  static std::mutex mu;
  static MpvApi api;
  static bool attempted = false;
  static std::string cached_error;

  std::lock_guard<std::mutex> lock(mu);
  if (attempted) {
    if (!api.loaded() && error_out) {
      *error_out = cached_error;
    }
    return api.loaded() ? &api : nullptr;
  }
  attempted = true;

#if defined(RP_DASHBOARD_HAS_MPV_DEV) && RP_DASHBOARD_HAS_MPV_DEV
  api.client_api_version = &mpv_client_api_version;
  api.error_string = &mpv_error_string;
  api.free = &mpv_free;
  api.free_node_contents = &mpv_free_node_contents;
  api.create = &mpv_create;
  api.initialize = &mpv_initialize;
  api.terminate_destroy = &mpv_terminate_destroy;
  api.set_option_string = &mpv_set_option_string;
  api.command = &mpv_command;
  api.command_async = &mpv_command_async;
  api.command_ret = &mpv_command_ret;
  api.set_property = &mpv_set_property;
  api.set_property_string = &mpv_set_property_string;
  api.get_property = &mpv_get_property;
  api.get_property_string = &mpv_get_property_string;
  api.observe_property = &mpv_observe_property;
  api.set_wakeup_callback = &mpv_set_wakeup_callback;
  api.wait_event = &mpv_wait_event;
  api.request_log_messages = &mpv_request_log_messages;
  api.render_context_create = &mpv_render_context_create;
  api.render_context_set_update_callback = &mpv_render_context_set_update_callback;
  api.render_context_update = &mpv_render_context_update;
  api.render_context_render = &mpv_render_context_render;
  api.render_context_report_swap = &mpv_render_context_report_swap;
  api.render_context_free = &mpv_render_context_free;
  return &api;
#else
  const char* candidates[] = {"libmpv.so.2", "libmpv.so", "libmpv.so.1"};
  void* handle = nullptr;
  for (const char* lib_name : candidates) {
    handle = dlopen(lib_name, RTLD_LAZY | RTLD_LOCAL);
    if (handle != nullptr) {
      break;
    }
  }
  if (!handle) {
    const char* dl_err = dlerror();
    cached_error = std::string("Unable to load libmpv runtime library (libmpv.so.2): ") +
                   (dl_err ? dl_err : "unknown dlopen error");
    if (error_out) {
      *error_out = cached_error;
    }
    return nullptr;
  }

  MpvApi loaded{};
  bool ok =
      bind_symbol(handle, "mpv_client_api_version", loaded.client_api_version, cached_error) &&
      bind_symbol(handle, "mpv_error_string", loaded.error_string, cached_error) &&
      bind_symbol(handle, "mpv_free", loaded.free, cached_error) &&
      bind_symbol(handle, "mpv_free_node_contents", loaded.free_node_contents, cached_error) &&
      bind_symbol(handle, "mpv_create", loaded.create, cached_error) &&
      bind_symbol(handle, "mpv_initialize", loaded.initialize, cached_error) &&
      bind_symbol(handle, "mpv_terminate_destroy", loaded.terminate_destroy, cached_error) &&
      bind_symbol(handle, "mpv_set_option_string", loaded.set_option_string, cached_error) &&
      bind_symbol(handle, "mpv_command", loaded.command, cached_error) &&
      bind_symbol(handle, "mpv_command_async", loaded.command_async, cached_error) &&
      bind_symbol(handle, "mpv_command_ret", loaded.command_ret, cached_error) &&
      bind_symbol(handle, "mpv_set_property", loaded.set_property, cached_error) &&
      bind_symbol(handle, "mpv_set_property_string", loaded.set_property_string, cached_error) &&
      bind_symbol(handle, "mpv_get_property", loaded.get_property, cached_error) &&
      bind_symbol(handle, "mpv_get_property_string", loaded.get_property_string, cached_error) &&
      bind_symbol(handle, "mpv_observe_property", loaded.observe_property, cached_error) &&
      bind_symbol(handle, "mpv_set_wakeup_callback", loaded.set_wakeup_callback, cached_error) &&
      bind_symbol(handle, "mpv_wait_event", loaded.wait_event, cached_error) &&
      bind_symbol(handle, "mpv_request_log_messages", loaded.request_log_messages, cached_error) &&
      bind_symbol(handle, "mpv_render_context_create", loaded.render_context_create, cached_error) &&
      bind_symbol(handle, "mpv_render_context_set_update_callback",
                  loaded.render_context_set_update_callback, cached_error) &&
      bind_symbol(handle, "mpv_render_context_update", loaded.render_context_update, cached_error) &&
      bind_symbol(handle, "mpv_render_context_render", loaded.render_context_render, cached_error) &&
      bind_symbol(handle, "mpv_render_context_report_swap", loaded.render_context_report_swap,
                  cached_error) &&
      bind_symbol(handle, "mpv_render_context_free", loaded.render_context_free, cached_error);

  if (!ok) {
    dlclose(handle);
    if (error_out) {
      *error_out = cached_error;
    }
    return nullptr;
  }

  api = loaded;
  return &api;
#endif
}

}  // namespace rp::dashboard::extract
