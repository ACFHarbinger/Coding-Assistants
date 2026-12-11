#pragma once

// Qt-free helpers the S2 Agents screens (ca-tasks, ca-board, ca-schedule, ca-channels)
// share: what a failed CA control reply means to the user, and typed reads of JSON
// fields. CA control answers errors as {"error": message} with the JobError's status;
// an OVERSEER route called by another account gets 403 "overseer role required"
// (control/src/server/accounts.py).

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "core/json/json_util.hpp"

namespace rp::dashboard::ca_work {

enum class Problem {
  kNone,
  kUnreachable,  // no HTTP reply
  kUnauthorized, // 401: no token or a bad one
  kRefused,      // 403: the account lacks the role (or the host/origin gate said no)
  kRejected,     // 4xx: the server refused the request itself (bad input, not found)
  kServer,       // 5xx or a reply that does not parse
};

struct ReplyView {
  Problem problem = Problem::kNone;
  std::string text;  // one line for a banner; empty when problem is kNone
};

// Describes one reply. `server_error` is the "error" field of the body (may be empty),
// `transport_error` Qt's text when no reply arrived. 2xx is kNone.
ReplyView describe_reply(int http_status, const std::string& server_error,
                         const std::string& transport_error);

// True when a 403 came from the role check, so the text names the overseer account.
bool is_role_refusal(int http_status, const std::string& server_error);

// Typed field reads; a missing key or a value of another type gives the fallback.
std::string str_field(const json_util::JsonValue& obj, const std::string& key,
                      const std::string& fallback = "");
std::optional<std::string> opt_str_field(const json_util::JsonValue& obj, const std::string& key);
int64_t int_field(const json_util::JsonValue& obj, const std::string& key, int64_t fallback = 0);
std::optional<int64_t> opt_int_field(const json_util::JsonValue& obj, const std::string& key);
std::optional<double> opt_num_field(const json_util::JsonValue& obj, const std::string& key);
bool bool_field(const json_util::JsonValue& obj, const std::string& key, bool fallback = false);
std::vector<std::string> str_list_field(const json_util::JsonValue& obj, const std::string& key);

// "a, b, c"; `empty` when the list is empty.
std::string join(const std::vector<std::string>& items, const std::string& sep = ", ",
                 const std::string& empty = "");

// Query-string value, percent-encoded.
std::string query_value(const std::string& raw);

// True when Rust's str::trim() leaves nothing: every code point is Unicode White_Space
// (char::is_whitespace; the same set as control/src/agents/store/text.py). Bytes that are
// not UTF-8 count as text.
bool is_rust_blank(const std::string& utf8);

// RFC 3339 "2030-01-01T09:00:00.123+00:00" shown as "2030-01-01 09:00:00"; anything else
// as given. Empty stays empty.
std::string short_time(const std::string& rfc3339);

}  // namespace rp::dashboard::ca_work
