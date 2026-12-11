#pragma once

// Qt-free pieces shared by the ca-overview and ca-ops screens: the seam to
// CA control, how a failed reply is described, tones, and small JSON and number helpers.
// The Qt side of the seam is ca_api_transport.hpp, which sends through the dashboard's
// ApiClient. Tests hand a screen a fake CaTransport instead.

#include <cstdint>
#include <functional>
#include <optional>
#include <string>
#include <vector>

#include "core/json/json_util.hpp"

namespace rp::dashboard::ca_overview_ops {

// One reply from CA control. `status` is 0 when no HTTP reply arrived; `transport_error`
// then says why.
struct CaReply {
  int status = 0;
  std::string body;
  std::string transport_error;

  bool ok() const { return status >= 200 && status < 300; }
};

using CaReplyFn = std::function<void(const CaReply&)>;

// How a screen talks to CA control. `json_body` is empty for a GET. `done` runs once,
// on the screen's thread; a fake may run it before send() returns.
class CaTransport {
 public:
  virtual ~CaTransport() = default;
  virtual void send(const std::string& verb, const std::string& path, const std::string& json_body,
                    CaReplyFn done) = 0;
};

// Colour roles. The Qt side maps them to the active theme's palette (ok, warn, error,
// text_muted), so no screen hard-codes a colour.
enum class Tone { kNormal, kOk, kWarn, kError, kMuted };

// True when control has no such route: a 404 whose error text is exactly "not found" (or
// empty), as control's handler answers an unknown path. A 404 for a missing record on a
// route that exists ("not found: no budget set for chat") is not one.
bool is_unknown_route(const CaReply& reply);

// True for a 501: the route exists but control answers "not ported yet: <name>" until a seam
// another lane owns is installed (for example lane P10's /ca/mcp rows).
bool is_not_ported(const CaReply& reply);

// An unknown route or a 501: the feature is not there yet, which is not an error of the
// screen or the user. Screens show it in the muted tone.
bool is_not_available(const CaReply& reply);

// What a failed reply means for the user, in one line:
//   no reply            "CA control is not reachable (<reason>)"
//   403                 "<what> needs the overseer role (<server text>)"
//   unknown route 404   "<what> is not available from control yet"
//   501                 "<what> is not ready in control yet (<server text>)"
//   other (and 404s)    "<what> failed: HTTP <n>: <server error text>"
std::string describe_failure(const CaReply& reply, const std::string& what);

// The "error" text of a `{"error": ...}` body, else the body itself (trimmed, at most
// 200 bytes), else "".
std::string error_text(const std::string& body);

// Parses `body`; false when it is not JSON.
bool parse_json(const std::string& body, json_util::JsonValue& out);

// Field readers that never throw: a missing key, null or a wrong type gives the fallback.
std::string str_at(const json_util::JsonValue& obj, const std::string& key,
                   const std::string& fallback = "");
double num_at(const json_util::JsonValue& obj, const std::string& key, double fallback = 0.0);
int64_t int_at(const json_util::JsonValue& obj, const std::string& key, int64_t fallback = 0);
bool bool_at(const json_util::JsonValue& obj, const std::string& key, bool fallback = false);
// std::nullopt for a missing key or null.
std::optional<double> opt_num_at(const json_util::JsonValue& obj, const std::string& key);
std::optional<bool> opt_bool_at(const json_util::JsonValue& obj, const std::string& key);
std::optional<std::string> opt_str_at(const json_util::JsonValue& obj, const std::string& key);
// The strings of an array field (non-strings skipped).
std::vector<std::string> strings_at(const json_util::JsonValue& obj, const std::string& key);
// The array at `key`, or an empty one.
const json_util::JsonArray& array_at(const json_util::JsonValue& obj, const char* key);

// "1,234,567" (group separators every three digits; negative numbers keep their sign).
std::string group_digits(int64_t value);
// A number with at most `decimals` decimals and no trailing zeros: 2 -> "2", 2.5 -> "2.5".
std::string format_number(double value, int decimals = 2);
// "512 B", "1.5 KiB", "3.2 GiB" (binary units, one decimal from KiB up).
std::string format_bytes(double bytes);
// "42%" (rounded).
std::string format_percent(double percent);
// A query-string value, percent-encoded.
std::string query_value(const std::string& raw);
// One path segment for a {id} parameter. Control matches the raw path against
// [A-Za-z0-9_][A-Za-z0-9_.:-]{0,127} and does not decode it, so those characters stay as
// they are; anything else is percent-encoded (and then matches no route).
std::string path_segment(const std::string& raw);

}  // namespace rp::dashboard::ca_overview_ops
