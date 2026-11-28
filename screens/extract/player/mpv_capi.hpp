#pragma once

// libmpv C API compatibility shim for the native Extract player (#217).
//
// When `libmpv-dev` is installed (CMake detects pkg-config `mpv` and defines
// `RP_DASHBOARD_HAS_MPV_DEV=1`), this header includes the system `<mpv/client.h>`,
// `<mpv/render.h>`, and `<mpv/render_gl.h>` directly.
//
// When `libmpv-dev` headers are not yet installed (e.g. only `libmpv2` runtime
// `/usr/lib/x86_64-linux-gnu/libmpv.so.2` is on disk), this header provides the
// exact ABI-compatible libmpv 2.5 declarations so `extract_player_core` and the
// live `libmpv.so.2` integration tests compile and run cleanly via `dlopen`.

#if defined(RP_DASHBOARD_HAS_MPV_DEV) && RP_DASHBOARD_HAS_MPV_DEV

#include <mpv/client.h>
#include <mpv/render.h>
#include <mpv/render_gl.h>

#else

#include <cstddef>
#include <cstdint>

extern "C" {

typedef struct mpv_handle mpv_handle;
typedef struct mpv_render_context mpv_render_context;

typedef enum mpv_error {
  MPV_ERROR_SUCCESS = 0,
  MPV_ERROR_EVENT_QUEUE_FULL = -1,
  MPV_ERROR_NOMEM = -2,
  MPV_ERROR_UNINITIALIZED = -3,
  MPV_ERROR_INVALID_PARAMETER = -4,
  MPV_ERROR_OPTION_NOT_FOUND = -5,
  MPV_ERROR_OPTION_FORMAT = -6,
  MPV_ERROR_OPTION_ERROR = -7,
  MPV_ERROR_PROPERTY_NOT_FOUND = -8,
  MPV_ERROR_PROPERTY_FORMAT = -9,
  MPV_ERROR_PROPERTY_UNAVAILABLE = -10,
  MPV_ERROR_PROPERTY_ERROR = -11,
  MPV_ERROR_COMMAND = -12,
  MPV_ERROR_LOADING_FAILED = -13,
  MPV_ERROR_AO_INIT_FAILED = -14,
  MPV_ERROR_VO_INIT_FAILED = -15,
  MPV_ERROR_NOTHING_TO_PLAY = -16,
  MPV_ERROR_UNKNOWN_FORMAT = -17,
  MPV_ERROR_UNSUPPORTED = -18,
  MPV_ERROR_NOT_IMPLEMENTED = -19,
  MPV_ERROR_GENERIC = -20
} mpv_error;

typedef enum mpv_format {
  MPV_FORMAT_NONE = 0,
  MPV_FORMAT_STRING = 1,
  MPV_FORMAT_OSD_STRING = 2,
  MPV_FORMAT_FLAG = 3,
  MPV_FORMAT_INT64 = 4,
  MPV_FORMAT_DOUBLE = 5,
  MPV_FORMAT_NODE = 6,
  MPV_FORMAT_NODE_ARRAY = 7,
  MPV_FORMAT_NODE_MAP = 8,
  MPV_FORMAT_BYTE_ARRAY = 9
} mpv_format;

typedef struct mpv_node mpv_node;
typedef struct mpv_node_list mpv_node_list;
typedef struct mpv_byte_array mpv_byte_array;

struct mpv_byte_array {
  void* data;
  size_t size;
};

struct mpv_node {
  union {
    char* string;
    int flag;
    int64_t int64;
    double double_;
    mpv_node_list* list;
    mpv_byte_array* ba;
  } u;
  mpv_format format;
};

struct mpv_node_list {
  int num;
  mpv_node* values;
  char** keys;
};

typedef enum mpv_event_id {
  MPV_EVENT_NONE = 0,
  MPV_EVENT_SHUTDOWN = 1,
  MPV_EVENT_LOG_MESSAGE = 2,
  MPV_EVENT_GET_PROPERTY_REPLY = 3,
  MPV_EVENT_SET_PROPERTY_REPLY = 4,
  MPV_EVENT_COMMAND_REPLY = 5,
  MPV_EVENT_START_FILE = 6,
  MPV_EVENT_END_FILE = 7,
  MPV_EVENT_FILE_LOADED = 8,
  MPV_EVENT_IDLE = 11,
  MPV_EVENT_TICK = 14,
  MPV_EVENT_CLIENT_MESSAGE = 16,
  MPV_EVENT_VIDEO_RECONFIG = 17,
  MPV_EVENT_AUDIO_RECONFIG = 18,
  MPV_EVENT_SEEK = 20,
  MPV_EVENT_PLAYBACK_RESTART = 21,
  MPV_EVENT_PROPERTY_CHANGE = 22,
  MPV_EVENT_QUEUE_OVERFLOW = 24,
  MPV_EVENT_HOOK = 25
} mpv_event_id;

typedef struct mpv_event_property {
  const char* name;
  mpv_format format;
  void* data;
} mpv_event_property;

typedef enum mpv_end_file_reason {
  MPV_END_FILE_REASON_EOF = 0,
  MPV_END_FILE_REASON_STOP = 2,
  MPV_END_FILE_REASON_QUIT = 3,
  MPV_END_FILE_REASON_ERROR = 4,
  MPV_END_FILE_REASON_REDIRECT = 5
} mpv_end_file_reason;

typedef struct mpv_event_end_file {
  mpv_end_file_reason reason;
  int error;
  int64_t playlist_entry_id;
  int64_t playlist_insert_id;
  int playlist_insert_num_entries;
} mpv_event_end_file;

typedef struct mpv_event_log_message {
  const char* prefix;
  const char* level;
  const char* text;
  int log_level;
} mpv_event_log_message;

typedef struct mpv_event {
  mpv_event_id event_id;
  int error;
  uint64_t reply_userdata;
  void* data;
} mpv_event;

typedef enum mpv_render_param_type {
  MPV_RENDER_PARAM_INVALID = 0,
  MPV_RENDER_PARAM_API_TYPE = 1,
  MPV_RENDER_PARAM_OPENGL_INIT_PARAMS = 2,
  MPV_RENDER_PARAM_OPENGL_FBO = 3,
  MPV_RENDER_PARAM_FLIP_Y = 4,
  MPV_RENDER_PARAM_DEPTH = 5,
  MPV_RENDER_PARAM_ICC_PROFILE = 6,
  MPV_RENDER_PARAM_AMBIENT_LIGHT = 7,
  MPV_RENDER_PARAM_X11_DISPLAY = 8,
  MPV_RENDER_PARAM_WL_DISPLAY = 9,
  MPV_RENDER_PARAM_ADVANCED_CONTROL = 10,
  MPV_RENDER_PARAM_NEXT_FRAME_INFO = 11,
  MPV_RENDER_PARAM_BLOCK_FOR_TARGET_TIME = 12,
  MPV_RENDER_PARAM_SKIP_RENDERING = 13,
  MPV_RENDER_PARAM_DRM_DISPLAY = 14,
  MPV_RENDER_PARAM_DRM_DRAW_SURFACE_SIZE = 15,
  MPV_RENDER_PARAM_DRM_DISPLAY_V2 = 16,
  MPV_RENDER_PARAM_SW_SIZE = 17,
  MPV_RENDER_PARAM_SW_FORMAT = 18,
  MPV_RENDER_PARAM_SW_STRIDE = 19,
  MPV_RENDER_PARAM_SW_POINTER = 20
} mpv_render_param_type;

typedef struct mpv_render_param {
  mpv_render_param_type type;
  void* data;
} mpv_render_param;

#define MPV_RENDER_API_TYPE_OPENGL "opengl"
#define MPV_RENDER_API_TYPE_SW "sw"

typedef enum mpv_render_update_flag {
  MPV_RENDER_UPDATE_FRAME = 1 << 0
} mpv_render_update_flag;

typedef void (*mpv_render_update_fn)(void* cb_ctx);

typedef struct mpv_opengl_init_params {
  void* (*get_proc_address)(void* ctx, const char* name);
  void* get_proc_address_ctx;
} mpv_opengl_init_params;

typedef struct mpv_opengl_fbo {
  int fbo;
  int w;
  int h;
  int internal_format;
} mpv_opengl_fbo;

}  // extern "C"

#endif  // RP_DASHBOARD_HAS_MPV_DEV
