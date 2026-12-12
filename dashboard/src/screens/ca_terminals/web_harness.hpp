#pragma once

// DeepSeek's official dsh web-app harness, Qt-free. Control owns the local HTTP
// server (POST /ca/harness/web/start|stop, GET /ca/harness/web/status). The
// dashboard embeds the printed URL; it is not a PTY.

#include <optional>
#include <string>

#include "grid_layout.hpp"

namespace rp::dashboard::ca_terminals {

inline constexpr const char* kWebAppKind = "web_app";
inline constexpr const char* kWebStartPath = "/ca/harness/web/start";
inline constexpr const char* kWebStatusPath = "/ca/harness/web/status";
inline constexpr const char* kWebStopPath = "/ca/harness/web/stop";

std::string web_start_body(const std::string& harness, const std::string& workspace);
std::string web_stop_body(const std::string& harness, const std::string& workspace);
std::string web_status_path(const std::string& harness, const std::string& workspace);

struct WebHarnessSession {
  std::string harness;
  std::string workspace;
  std::string url;
  std::string detail;
  int port = 0;
  long pid = -1;
};

std::optional<WebHarnessSession> parse_web_session(const std::string& body);

}  // namespace rp::dashboard::ca_terminals
